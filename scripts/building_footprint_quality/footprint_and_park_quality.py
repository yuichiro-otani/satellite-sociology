#!/usr/bin/env python3
"""SS-023–026 supplemental ROI, Overture, and park audits.

Read-only with respect to original frozen inputs and manuscript files.
Outputs are placed in outputs/generated/footprint_and_park_quality/.

Run from the repository root using the module or notebook.

Or supply --project-root and --park-geojson.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import box
from shapely.ops import unary_union
import requests

CONFIG = {
    "shinagawa": {
        "bbox": (35.58664, 139.70251, 35.63170, 139.75783),
        "crs": "EPSG:32654",
        "baseline_date": "2025-09-08",
        "expected_buildings": 67402,
    },
    "christchurch": {
        "bbox": (-43.55246, 172.58930, -43.50754, 172.65126),
        "crs": "EPSG:32759",
        "baseline_date": "2026-02-01",
        "expected_buildings": 28209,
    },
}

PARK_LAYER = (
    "https://gis.ccc.govt.nz/server/rest/services/"
    "OpenData/GreenAsset/FeatureServer/12"
)
PARK_QUERY = PARK_LAYER + "/query"
PARK_WHERE = "ParkName LIKE '%Hagley%' OR ParkName LIKE '%Botanic%'"


def roi_polygon(city: str, dest_crs: Any):
    south, west, north, east = CONFIG[city]["bbox"]
    return gpd.GeoSeries([box(west, south, east, north)], crs="EPSG:4326").to_crs(dest_crs).iloc[0]


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_root(explicit: str | None = None) -> Path:
    if explicit:
        base = Path(explicit).expanduser().resolve()
        if not (base / "data/parquet").exists():
            raise FileNotFoundError(f"Frozen data directory missing under {base}")
        return base
    for candidate in (Path.cwd(), Path.cwd() / "Satellite_Sociology"):
        if (candidate / "data/parquet").exists():
            return candidate.resolve()
    raise FileNotFoundError(
        "Cannot find data/parquet. Run this script from Satellite_Sociology "
        "or pass --project-root PATH"
    )


def source_path(root: Path, city: str, kind: str) -> Path:
    if kind == "buildings":
        name = "buildings.parquet.gz"
    elif kind == "ndvi":
        name = f"ndvi_{CONFIG[city]['baseline_date']}.parquet.gz"
    else:
        raise ValueError(kind)
    p = root / "data" / "parquet" / city / name
    if not p.is_file():
        raise FileNotFoundError(p)
    return p


def load_buildings(root: Path, city: str) -> gpd.GeoDataFrame:
    gdf = gpd.read_parquet(source_path(root, city, "buildings"))
    if gdf.crs is None:
        raise ValueError(f"{city}: missing building CRS; do not assume one")
    if "geometry" not in gdf.columns:
        raise ValueError(f"{city}: no geometry in frozen building file")
    return gdf


def building_qc(root: Path, output: Path) -> tuple[dict, pd.DataFrame]:
    rows = []
    cached = {}
    for city in CONFIG:
        p = source_path(root, city, "buildings")
        gdf = load_buildings(root, city)
        cached[city] = gdf
        projected = gdf.to_crs(CONFIG[city]["crs"])
        valid = gdf.geometry.notna() & ~gdf.geometry.is_empty
        geom_type = gdf.geometry.geom_type.value_counts(dropna=False).to_dict()
        all_polygon = projected.geometry.geom_type.isin(["Polygon", "MultiPolygon"])
        areas = projected.geometry.area
        centroids = projected.geometry.centroid
        roi = roi_polygon(city, projected.crs)
        id_col = "id" if "id" in gdf.columns else None
        duplicate_ids = int(gdf[id_col].dropna().duplicated().sum()) if id_col else None
        # Exact duplicate WKB is a useful diagnostic but not an accuracy reference.
        duplicate_wkb = int(gdf.geometry.to_wkb(hex=True).duplicated().sum())
        row = {
            "city": city,
            "path": str(p),
            "sha256": checksum(p),
            "bytes": p.stat().st_size,
            "records": len(gdf),
            "expected_records": CONFIG[city]["expected_buildings"],
            "matches_paper_count": len(gdf) == CONFIG[city]["expected_buildings"],
            "source_crs": str(gdf.crs),
            "analysis_crs": str(projected.crs),
            "columns": ",".join(map(str, gdf.columns)),
            "null_geometry": int(gdf.geometry.isna().sum()),
            "empty_geometry": int(gdf.geometry.is_empty.sum()),
            "invalid_geometry": int((~gdf.geometry.is_valid & valid).sum()),
            "non_polygon_geometry": int((~all_polygon).sum()),
            "centroid_outside_roi": int((~centroids.intersects(roi)).sum()),
            "duplicate_ids": duplicate_ids,
            "duplicate_exact_wkb": duplicate_wkb,
            "area_min_m2": float(areas.min()),
            "area_p01_m2": float(areas.quantile(.01)),
            "area_median_m2": float(areas.median()),
            "area_p99_m2": float(areas.quantile(.99)),
            "area_max_m2": float(areas.max()),
            "area_le_1m2": int((areas <= 1).sum()),
            "geometry_types": json.dumps(geom_type, ensure_ascii=False),
            "source_release_stated_in_manuscript": "2024-08-20.0",
            "source_extract_timestamp": "not established from frozen file",
            "source_attribution_validation": "not performed without original source metadata",
        }
        rows.append(row)
        print(f"[SS-025] {city}: {len(gdf):,} buildings; invalid={row['invalid_geometry']}; sha256={row['sha256'][:12]}...")
    result = pd.DataFrame(rows)
    result.to_csv(output / "overture_building_qc.csv", index=False)
    return cached, result


def boundary_qc(root: Path, output: Path, cached_buildings: dict) -> pd.DataFrame:
    records = []
    for city, raw in cached_buildings.items():
        cfg = CONFIG[city]
        proj = raw.to_crs(cfg["crs"])
        roi = roi_polygon(city, proj.crs)
        for radius in (50, 100):
            buffers = proj.geometry.buffer(radius)
            # For a finite ROI, buffers may extend beyond the area where frozen NDVI was sampled.
            outside_area = buffers.difference(roi).area
            full_area = buffers.area
            fractions = (outside_area / full_area).replace([np.inf, -np.inf], np.nan)
            touched = outside_area > 1e-8
            records.append({
                "city": city,
                "date": cfg["baseline_date"],
                "radius_m": radius,
                "buildings": len(raw),
                "buildings_with_buffer_outside_ROI": int(touched.sum()),
                "percentage_buildings_with_outside_buffer": float(touched.mean() * 100),
                "mean_fraction_buffer_area_outside_ROI": float(fractions.mean()),
                "max_fraction_buffer_area_outside_ROI": float(fractions.max()),
                "note": "geometric coverage risk; not an observed change in NDVI",
            })
        ndvi = gpd.read_parquet(source_path(root, city, "ndvi"))
        if ndvi.crs is None:
            raise ValueError(f"{city}: missing frozen NDVI CRS")
        ndvi_xy = ndvi.to_crs(cfg["crs"])
        n_outside = int((~ndvi_xy.geometry.intersects(roi)).sum())
        records.append({
            "city": city,
            "date": cfg["baseline_date"],
            "radius_m": "frozen_ndvi_extent",
            "buildings": len(raw),
            "frozen_ndvi_points": len(ndvi),
            "frozen_ndvi_points_outside_ROI": n_outside,
            "note": "number of stored NDVI points beyond nominal ROI; zero does not prove ROI-border neutrality",
        })
        print(f"[SS-026] {city}: NDVI points={len(ndvi):,}, outside ROI={n_outside:,}")
    out = pd.DataFrame(records)
    out.to_csv(output / "roi_boundary_coverage.csv", index=False)
    return out


def get_park_polygons(output: Path, park_file: str | None = None) -> tuple[gpd.GeoDataFrame, str]:
    if park_file:
        path = Path(park_file).expanduser().resolve()
        parks = gpd.read_file(path)
        source = str(path)
    else:
        params = {
            "where": PARK_WHERE,
            "outFields": "ParkID,ParkName,Type,LastEditDate",
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "geojson",
            "resultRecordCount": 2000,
        }
        response = requests.get(PARK_QUERY, params=params, timeout=(15, 90))
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            raise RuntimeError(f"CCC Parks API error: {data['error']}")
        if not data.get("features"):
            raise RuntimeError("CCC Park layer returned no Hagley/Botanic records")
        (output / "ccc_parks_api_response.geojson").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )
        parks = gpd.GeoDataFrame.from_features(data["features"], crs="EPSG:4326")
        source = PARK_QUERY
    if parks.crs is None:
        raise ValueError("Park GeoJSON lacks a CRS")
    if not len(parks):
        raise ValueError("Park polygon file is empty")
    names = (
        parks["ParkName"].astype(str) if "ParkName" in parks.columns
        else parks["name"].astype(str) if "name" in parks.columns
        else None
    )
    if names is None:
        raise ValueError("Park polygons lack ParkName/name; cannot audit feature selection")
    parks = parks.loc[names.str.contains("Hagley|Botanic", case=False, regex=True, na=False)].copy()
    if parks.empty:
        raise ValueError("No verified Hagley Park / Botanic Gardens polygon present")
    if (~parks.geometry.is_valid).any():
        raise ValueError("Invalid CCC park geometry; inspect before analysis")
    types = parks.geometry.geom_type
    if not types.isin(["Polygon", "MultiPolygon"]).all():
        raise ValueError("Park layer contains non-polygon geometries")
    return parks, source


def ndvi_per_building(buildings: gpd.GeoDataFrame, ndvi: gpd.GeoDataFrame, crs: str) -> pd.Series:
    b = buildings.to_crs(crs)
    n = ndvi.to_crs(crs)
    field = "ndvi" if "ndvi" in n.columns else "value" if "value" in n.columns else None
    if field is None:
        raise ValueError(f"NDVI field missing; columns: {list(n.columns)}")
    rings = b[["geometry"]].copy()
    rings.geometry = b.geometry.buffer(50)
    hits = gpd.sjoin(rings, n[[field, "geometry"]], how="left", predicate="intersects")
    return hits.groupby(level=0)[field].mean().reindex(b.index)


def parks_impact(root: Path, output: Path, cached_buildings: dict, park_file: str | None = None) -> dict:
    parks, source = get_park_polygons(output, park_file)
    parks = parks.to_crs(CONFIG["christchurch"]["crs"])
    if "ParkName" in parks.columns:
        name_col = "ParkName"
    else:
        name_col = "name"
    roi = roi_polygon("christchurch", parks.crs)
    parks = parks.loc[parks.geometry.intersects(roi)].copy()
    if parks.empty:
        raise ValueError("Park features do not intersect Christchurch ROI")
    park_geom = unary_union(parks.geometry.tolist())
    park_roi = park_geom.intersection(roi)
    # The union avoids double counting intersecting official park records.
    park_area = float(park_roi.area)
    roi_area = float(roi.area)
    park_band = park_geom.buffer(50).difference(park_geom).intersection(roi)
    band_area = float(park_band.area)
    if park_area == 0 or band_area == 0:
        raise ValueError("Park polygon/buffer area is zero; inspect official features")
    source_rows = []
    for _, r in parks.iterrows():
        source_rows.append({
            "park_id": r.get("ParkID"),
            "name": r[name_col],
            "type": r.get("Type"),
            "park_area_within_roi_km2": float(r.geometry.intersection(roi).area / 1e6),
            "source": source,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        })
    pd.DataFrame(source_rows).to_csv(output / "hagley_park_features.csv", index=False)

    b = cached_buildings["christchurch"].to_crs(CONFIG["christchurch"]["crs"]).copy()
    # Use same building order as frozen file and require valid polygon input.
    if (~b.geometry.is_valid).any():
        raise ValueError("Invalid frozen building polygons; resolve before park analysis")
    center = b.geometry.centroid
    inside = center.intersects(park_geom)
    nearby = (~inside) & center.intersects(park_band)
    footprint_buffer = b.geometry.buffer(50)
    intersects_park = footprint_buffer.intersects(park_geom)
    # With valid polygons, testing intersection has positive area avoids tangent-only false exposure.
    overlapping = intersects_park.copy()
    if overlapping.any():
        overlapping.loc[overlapping] = footprint_buffer.loc[overlapping].intersection(park_geom).area > 1e-8
    n = gpd.read_parquet(source_path(root, "christchurch", "ndvi"))
    bvei = ndvi_per_building(b, n, CONFIG["christchurch"]["crs"])

    flags = pd.DataFrame({
        "building_row": np.arange(len(b)),
        "building_id": b["id"].astype(str).values if "id" in b else np.arange(len(b)),
        "centroid_in_park": inside.to_numpy(),
        "centroid_in_outer_50m_band": nearby.to_numpy(),
        "buffer50_intersects_park": intersects_park.to_numpy(),
        "buffer50_positive_overlap_with_park": overlapping.to_numpy(),
        "BVEI": bvei.to_numpy(),
    })
    flags.to_csv(output / "hagley_park_building_flags.csv", index=False)
    groups = {
        "centroid_inside_park": inside,
        "centroid_outside_within_50m": nearby,
        "other_buildings": ~(inside | nearby),
        "buffer_intersects_park": intersects_park,
        "buffer_positive_overlap": overlapping,
        "buffer_not_intersecting_park": ~intersects_park,
    }
    rows = []
    for label, indicator in groups.items():
        vals = bvei.loc[indicator]
        rows.append({
            "group": label,
            "N": int(indicator.sum()),
            "pct_all_buildings": float(indicator.mean() * 100),
            "mean_BVEI": float(vals.mean()),
            "median_BVEI": float(vals.median()),
            "n_valid_BVEI": int(vals.notna().sum()),
        })
    all_mean = float(bvei.mean())
    n_unaffected = int((~intersects_park).sum())
    nonpark_mean = float(bvei.loc[~intersects_park].mean())
    global_summary = {
        "source": source,
        "records": len(parks),
        "included_park_names": sorted(parks[name_col].astype(str).unique().tolist()),
        "roi_km2": roi_area / 1e6,
        "park_union_in_roi_km2": park_area / 1e6,
        "park_share_roi_pct": park_area / roi_area * 100,
        "outside_50m_band_in_roi_km2": band_area / 1e6,
        "buildings_in_park": int(inside.sum()),
        "buildings_per_park_km2": float(inside.sum() / (park_area / 1e6)),
        "buildings_50m_outside": int(nearby.sum()),
        "buildings_per_outside_band_km2": float(nearby.sum() / (band_area / 1e6)),
        "buildings_buffer50_intersects_park": int(intersects_park.sum()),
        "buildings_buffer50_intersects_pct": float(intersects_park.mean() * 100),
        "overall_mean_BVEI": all_mean,
        "mean_BVEI_excluding_park_buffer_exposed_buildings": nonpark_mean,
        "exclusion_difference_in_mean_BVEI": nonpark_mean - all_mean,
        "unexposed_buildings": n_unaffected,
        "interpretation": "targeted exclusion sensitivity; NOT an ROI-placement counterfactual or physical removal of park NDVI",
    }
    pd.DataFrame(rows).to_csv(output / "hagley_park_impact.csv", index=False)
    (output / "hagley_park_summary.json").write_text(
        json.dumps(global_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[SS-024] park ROI area={park_area/1e6:.3f} km2; "
        f"buffer-exposed buildings={int(intersects_park.sum()):,}/{len(b):,}; "
        f"BVEI mean delta={nonpark_mean-all_mean:.6f}"
    )
    return global_summary


def run(root_arg: str | None = None, park_geojson: str | None = None, no_park_fetch: bool = True) -> dict:
    root = project_root(root_arg)
    output = root / "outputs" / "generated" / "footprint_and_park_quality"
    output.mkdir(parents=True, exist_ok=True)
    print("Frozen data root:", root)
    print("Output directory:", output)
    cached, qc = building_qc(root, output)
    border = boundary_qc(root, output, cached)
    park = None
    park_error = None
    if not no_park_fetch or park_geojson:
        try:
            park = parks_impact(root, output, cached, park_geojson)
        except Exception as exc:
            park_error = f"{type(exc).__name__}: {exc}"
            print("[SS-024 INCOMPLETE] Park measurement failed:", park_error)
    else:
        park_error = "Park measurement deliberately skipped"
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "outputs": str(output),
        "park_source": PARK_LAYER,
        "SS025_buildings_qc_complete": True,
        "SS026_geometric_boundary_audit_complete": True,
        "SS024_park_measurement_complete": park is not None,
        "SS024_park_error": park_error,
        "caution": "Independent geometric and source diagnostics; no source file has been changed. Original extraction date and historical scene-selection rule cannot be deduced from frozen Parquet.",
    }
    (output / "quality_run_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {"root": root, "output": output, "building_qc": qc, "boundary_qc": border, "park": park, "manifest": manifest}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", help="Directory containing data/parquet/")
    parser.add_argument("--park-geojson", help="Offline CCC Hagley/Botanic Parks GeoJSON, if already downloaded")
    parser.add_argument("--allow-park-fetch", action="store_true", help="Opt into current public park data query (not a frozen snapshot)")
    args = parser.parse_args()
    run(args.project_root, args.park_geojson, not args.allow_park_fetch)
