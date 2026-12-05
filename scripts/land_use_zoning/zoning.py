#!/usr/bin/env python3
"""Satellite Sociology R02 | Official zoning acquisition and frozen-BVEI join.

Downloads:
 Tokyo metropolitan zoning Shapefile (legal status 2025-03-31)
 Christchurch City Council DPZone (CURRENT service snapshot; no historical moment)

Uses frozen Overture GeoParquet, never re-downloads/replaces building data.
Uses a supplied frozen BVEI CSV for each city. Default is ring_buffer_<city>.csv.

Outputs per city: zoning GeoParquet; building_zoning GeoParquet/CSV;
zoning_summary.csv, hypothesis_a.csv, provenance.json, join_quality.csv.

This is an associational exploratory analysis, not a causal or historical zoning test.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import io
import json
import re
import sys
import zipfile

import numpy as np
import pandas as pd
import geopandas as gpd
import requests
from shapely.geometry import box
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

TOKYO_ZIP_URL = "https://www.opendata.metro.tokyo.lg.jp/toshiseibi/gis01_youtochiiki.zip"
TOKYO_DATA_DESCRIPTION = "https://www.opendata.metro.tokyo.lg.jp/toshiseibi/gis_teigisho.pdf"
CCC_URL = "https://gis.ccc.govt.nz/server/rest/services/OpenData/DistrictPlan/FeatureServer/78"
TOKYO_REFERENCE_DATE = "2025-03-31"
IMAGE_DATES = {"shinagawa": "2025-09-08", "christchurch": "2026-02-01"}
CRS_LOCAL = {"shinagawa": "EPSG:32654", "christchurch": "EPSG:32759"}
# WGS84 bbox (lon,lat,lon,lat), identical to manuscript ROI extents.
ROI = {
    "shinagawa": (139.70251, 35.58664, 139.75783, 35.63170),
    "christchurch": (172.58930, -43.55246, 172.65126, -43.50754),
}
TOKYO_ZONE_CODES = {
    1: "First-class low-rise residential", 2: "Second-class low-rise residential",
    3: "First-class mid/high-rise residential", 4: "Second-class mid/high-rise residential",
    5: "First-class residential", 6: "Second-class residential",
    7: "Quasi-residential", 8: "Neighborhood commercial",
    9: "Commercial", 10: "Quasi-industrial", 11: "Industrial",
    12: "Exclusive industrial",
}


def session():
    s = requests.Session()
    retries = Retry(total=4, connect=4, read=4, backoff_factor=0.8,
                    status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retries))
    s.headers.update({"User-Agent": "SatelliteSociology-R02/1.0 (academic research)"})
    return s


def download_file(s, url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    with s.get(url, timeout=(20, 180), stream=True) as res:
        res.raise_for_status()
        with dest.with_suffix(dest.suffix + ".part").open("wb") as f:
            for chunk in res.iter_content(1024 * 1024):
                if chunk:
                    f.write(chunk)
    part = dest.with_suffix(dest.suffix + ".part")
    if not zipfile.is_zipfile(part):
        raise RuntimeError("Tokyo response was not a ZIP (check source URL): " + str(dest))
    part.replace(dest)
    return dest


def load_tokyo_zip(zip_path, extract_dir=None):
    if not zipfile.is_zipfile(zip_path):
        raise ValueError(f"Not a valid shapefile zip: {zip_path}")
    # zip may contain directories, so extract only to a controlled directory.
    root = Path(extract_dir) if extract_dir is not None else zip_path.parent / "tokyo_unpacked"
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        shp_names = [n for n in z.namelist() if n.lower().endswith(".shp")]
        if not shp_names:
            raise ValueError(f"Shapefile .shp not present in ZIP: {zip_path}")
        shp_names.sort(key=lambda n: ("用途" not in n and "youto" not in n.lower(), len(n)))
        selected = shp_names[0]
        stem = str(Path(selected).with_suffix(""))
        for member in z.namelist():
            if Path(member).is_absolute() or ".." in Path(member).parts:
                raise ValueError("Unsafe ZIP member path")
            if member == selected or str(Path(member).with_suffix("")) == stem:
                z.extract(member, root)
    shp = root / selected
    gdf = gpd.read_file(shp)
    if gdf.crs is None:
        # Tokyo datasets use JGD2011 Plane Rectangular CS IX / EPSG:6677.
        # Explicitly note assumed CRS; prefer provided .prj when available.
        print("WARNING: Tokyo .prj missing; assuming EPSG:6677", file=sys.stderr)
        gdf = gdf.set_crs("EPSG:6677")
    return gdf


def group_tokyo(code):
    try:
        code = int(float(code))
    except (TypeError, ValueError):
        return "Other/unknown"
    if 1 <= code <= 7:
        return "Residential"
    if code in (8, 9):
        return "Commercial"
    if code in (10, 11, 12):
        return "Industrial"
    return "Other/unknown"


def normalize_tokyo(gdf):
    if "TUP3F1" not in gdf.columns:
        raise ValueError(f"Tokyo 'TUP3F1' zoning code is missing: {list(gdf.columns)}")
    gdf = gdf.to_crs(4326)
    gdf = gdf.loc[gdf.intersects(box(*ROI["shinagawa"]))].copy()
    if gdf.empty:
        raise ValueError("Tokyo data has no polygons intersecting Shinagawa ROI; check CRS/source")
    gdf["zone_code"] = pd.to_numeric(gdf["TUP3F1"], errors="coerce").astype("Int64")
    gdf["zone_name"] = gdf.zone_code.map(TOKYO_ZONE_CODES).fillna("Unknown")
    gdf["zone_group"] = gdf.zone_code.map(group_tokyo)
    gdf["zone_origin"] = "Tokyo Metropolitan Government / 2025-03-31"
    gdf["zone_id"] = [f"tokyo-{i}" for i in range(len(gdf))]
    return gdf[["zone_id", "zone_name", "zone_group", "zone_code", "zone_origin", "geometry"]].reset_index(drop=True)


def ccc_get_json(s, params):
    r = s.get(CCC_URL + "/query", params=params, timeout=(20, 100))
    r.raise_for_status()
    try:
        data = r.json()
    except Exception as e:
        raise RuntimeError(f"CCC returned non-JSON response: {r.text[:120]}") from e
    if "error" in data:
        raise RuntimeError(f"CCC query failure: {data['error']}")
    return data


def download_ccc(s):
    b = ROI["christchurch"]
    common = {"where": "1=1", "geometry": ",".join(map(str, b)),
              "geometryType": "esriGeometryEnvelope", "inSR": 4326,
              "spatialRel": "esriSpatialRelIntersects"}
    # Obtain object IDs first, and fetch them in small, complete batches.
    id_data = ccc_get_json(s, {**common, "returnIdsOnly": "true", "f": "json"})
    object_ids = sorted({int(x) for x in id_data.get("objectIds") or []})
    if not object_ids:
        raise ValueError("CCC returned no zoning objectIDs for Christchurch ROI")
    oid_field = id_data.get("objectIdFieldName", "DPZoneID")
    features = []
    for start in range(0, len(object_ids), 100):
        ids = object_ids[start:start + 100]
        data = ccc_get_json(s, {"objectIds": ",".join(map(str, ids)),
                                "outFields": "*", "outSR": 4326,
                                "returnGeometry": "true", "f": "geojson"})
        part = data.get("features", [])
        if len(part) != len(ids):
            raise RuntimeError(f"CCC incomplete batch: wanted {len(ids)}, got {len(part)}")
        features.extend(part)
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    key = oid_field if oid_field in gdf.columns else "DPZoneID"
    if key not in gdf.columns or gdf[key].nunique() != len(object_ids):
        raise RuntimeError("CCC returned missing/duplicated zoning polygon IDs")
    return gdf


def group_ccc(type_name, type_group):
    t = (str(type_name or "") + " " + str(type_group or "")).lower()
    if "residential" in t:
        return "Residential"
    if any(x in t for x in ("commercial", "city centre", "town centre", "mixed use", "local centre")):
        return "Commercial"
    if "industrial" in t:
        return "Industrial"
    if any(x in t for x in ("open space", "recreation", "natural", "river", "park")):
        return "OpenSpace"
    if "rural" in t:
        return "Rural"
    return "Other/unknown"


def normalize_ccc(gdf, accepted_status=None):
    for col in ("Type", "TypeGroup", "LegalStatus"):
        if col not in gdf.columns:
            raise ValueError(f"Missing CCC {col}: {list(gdf.columns)}")
    gdf = gdf.to_crs(4326)
    if accepted_status:
        gdf = gdf.loc[gdf["LegalStatus"].isin(accepted_status)].copy()
    gdf = gdf.loc[gdf.intersects(box(*ROI["christchurch"]))].copy()
    if gdf.empty:
        raise ValueError("No matching CCC zoning polygons in ROI")
    gdf["zone_id"] = gdf["DPZoneID"].astype(str)
    gdf["zone_name"] = gdf["Type"].astype(str)
    gdf["zone_group"] = [group_ccc(t, g) for t, g in zip(gdf.Type, gdf.TypeGroup)]
    gdf["zone_origin"] = "Christchurch City Council / current service snapshot"
    fields = ["zone_id", "zone_name", "zone_group", "zone_origin", "TypeGroup", "LegalStatus",
              "CreatedByPlanChangeIdentifier", "CreateDate", "LastEditDate", "geometry"]
    return gdf[[x for x in fields if x in gdf.columns]].reset_index(drop=True)


def frozen_buildings(path):
    if not path.exists():
        raise FileNotFoundError("Frozen building GeoParquet unavailable: " + str(path))
    b = gpd.read_parquet(path)
    if b.crs is None or "geometry" not in b or "id" not in b:
        raise ValueError("Frozen buildings need CRS, 'geometry', 'id' columns")
    if b["id"].isna().any() or b["id"].duplicated().any():
        raise ValueError("Frozen building IDs null or duplicated")
    return b[["id", "geometry"]].copy()


def frozen_bvei(metrics_csv, city):
    if not metrics_csv.exists():
        raise FileNotFoundError("Existing BVEI CSV unavailable: " + str(metrics_csv))
    df = pd.read_csv(metrics_csv, dtype={"id": "string"})
    if "building_id" in df and "id" not in df:
        df = df.rename(columns={"building_id": "id"})
    if "id" not in df or "BVEI" not in df:
        raise ValueError("BVEI input requires id,BVEI: " + str(metrics_csv))
    if df.id.duplicated().any():
        raise ValueError("Duplicated BVEI IDs in " + str(metrics_csv))
    if "city" in df and df.city.notna().any() and set(df.city.dropna().str.lower()) != {city}:
        raise ValueError(f"CSV city mismatch: {city}")
    keep = [col for col in ("id", "BVEI", "LBVII", "area", "BVEI_ring", "ring_pixel_count") if col in df]
    return df[keep].copy()


def join_city(buildings, metrics, zones, city):
    b = buildings.copy().to_crs(CRS_LOCAL[city])
    z = zones.copy().to_crs(CRS_LOCAL[city])
    bp = b[["id", "geometry"]].copy()
    bp["geometry"] = bp.geometry.centroid
    z["zone_polygon_area_m2"] = z.geometry.area
    zone_fields = [c for c in z.columns if c != "geometry"] + ["geometry"]
    joined = gpd.sjoin(bp, z[zone_fields], how="left", predicate="intersects")
    joined["n_zone_matches"] = joined.groupby("id")["zone_id"].transform("count")
    # Keep one deterministic assignment: smallest polygon on boundaries; mark ambiguities.
    joined["_sort_area"] = joined["zone_polygon_area_m2"].fillna(np.inf)
    joined = joined.sort_values(["id", "_sort_area", "zone_id"], na_position="last")
    joined = joined.drop_duplicates("id", keep="first")
    joined = joined.drop(columns=["index_right", "_sort_area"], errors="ignore")
    df = joined.merge(metrics, on="id", how="left", validate="one_to_one", indicator=True)
    if len(df) != len(b):
        raise RuntimeError("Join broke frozen building population invariant")
    df["city"] = city
    df["source_zoning"] = "tokyo-metro-2025-03-31" if city == "shinagawa" else "ccc-current-snapshot"
    df["satellite_date"] = IMAGE_DATES[city]
    qa = {"city": city, "n_frozen_buildings": len(b),
          "n_zoning_assigned": int(df.zone_id.notna().sum()),
          "n_zoning_unmatched": int(df.zone_id.isna().sum()),
          "n_boundary_multiple_matches": int((df.n_zone_matches > 1).sum()),
          "n_bvei_assigned": int((df._merge == "both").sum()),
          "n_bvei_missing": int((df._merge != "both").sum())}
    df = df.drop(columns="_merge")
    return gpd.GeoDataFrame(df, geometry="geometry", crs=CRS_LOCAL[city]), qa


def aggregate(cityframes):
    dfs = [pd.DataFrame(g.drop(columns="geometry")) for g in cityframes]
    all_df = pd.concat(dfs, ignore_index=True)
    valid = all_df.loc[all_df["BVEI"].notna() & all_df["zone_group"].notna()].copy()
    summary = (valid.groupby(["city", "zone_group", "zone_name"], dropna=False)
               .agg(n_buildings=("id", "size"), mean_BVEI=("BVEI", "mean"),
                    median_BVEI=("BVEI", "median"), sd_BVEI=("BVEI", "std"),
                    mean_area_m2=("area", "mean") if "area" in valid else ("BVEI", "size"))
               .reset_index())
    rows = []
    for city, subset in valid.groupby("city"):
        r = subset[subset.zone_group == "Residential"]["BVEI"]
        c = subset[subset.zone_group == "Commercial"]["BVEI"]
        rows.append({"city": city, "n_residential": len(r), "n_commercial": len(c),
                     "residential_mean_BVEI": r.mean() if len(r) else np.nan,
                     "commercial_mean_BVEI": c.mean() if len(c) else np.nan,
                     "observed_delta_res_minus_com": (r.mean() - c.mean()) if len(r) and len(c) else np.nan,
                     "hypothesis": "residential BVEI greater than commercial BVEI (descriptive only)",
                     "inference": "NOT TESTED; no spatial-correlation-corrected inference",
                     "caveat": "No controls/causal effects; zone classification and snapshot date require validation"})
    return summary, pd.DataFrame(rows)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--workdir", type=Path, default=Path("outputs/generated/zoning"))
    p.add_argument("--frozen-root", type=Path, default=Path("data/parquet"),
                   help="Original frozen GeoParquet tree (never modified)")
    p.add_argument("--bvei-dir", type=Path, default=Path("outputs/generated/ring"),
                   help="Directory containing paired generated full/ring BVEI files")
    p.add_argument("--bvei-template", default="ring_buffer_{city}.csv")
    p.add_argument("--tokyo-zip", type=Path, help="Optional existing official Tokyo ZIP")
    p.add_argument("--ccc-geojson", type=Path, help="Optional predownloaded CCC DPZone GeoJSON")
    p.add_argument("--offline", action="store_true", help="No downloads; reuse cached input polygons")
    p.add_argument("--download-only", action="store_true", help="Acquire and standardize polygons, no building join")
    p.add_argument("--ccc-legal-status", nargs="*", default=None,
                   help="Only explicitly enumerated CCC status values; default preserves all & reports status counts")
    args = p.parse_args(argv)
    work = args.workdir
    raw, normal, out = work / "raw", work / "zoning", work / "results"
    for d in (raw, normal, out):
        d.mkdir(parents=True, exist_ok=True)
    sess = session()
    tokyo_zip = args.tokyo_zip or raw / "gis01_youtochiiki.zip"
    if not tokyo_zip.exists():
        if args.offline:
            raise FileNotFoundError("Tokyo ZIP unavailable in --offline mode: " + str(tokyo_zip))
        download_file(sess, TOKYO_ZIP_URL, tokyo_zip)
    tokyo = normalize_tokyo(load_tokyo_zip(tokyo_zip, raw / "tokyo_unpacked"))
    if args.ccc_geojson:
        ccc = gpd.read_file(args.ccc_geojson)
    elif (raw / "ccc_dpzone.geojson").exists():
        ccc = gpd.read_file(raw / "ccc_dpzone.geojson")
    else:
        if args.offline:
            raise FileNotFoundError("CCC GeoJSON missing in --offline mode")
        ccc = download_ccc(sess)
        ccc.to_file(raw / "ccc_dpzone.geojson", driver="GeoJSON")
    ccc = normalize_ccc(ccc, args.ccc_legal_status)
    for city, zone in (("shinagawa", tokyo), ("christchurch", ccc)):
        zone.to_parquet(normal / f"{city}_zoning.parquet")
        zone.to_file(normal / f"{city}_zoning.geojson", driver="GeoJSON")
        print(city, "zones", len(zone), "groups", zone.zone_group.value_counts().to_dict())
        if city == "christchurch":
            ccc.LegalStatus.value_counts(dropna=False).to_csv(out / "ccc_legal_status_counts.csv")
    meta = {"downloaded_utc": datetime.now(timezone.utc).isoformat(),
            "tokyo": {"url": TOKYO_ZIP_URL, "sha256_zip": sha256(tokyo_zip),
                      "reference_date": TOKYO_REFERENCE_DATE,
                      "metadata_url": TOKYO_DATA_DESCRIPTION,
                      "limitations": "legal reference date not acquisition date; not necessarily identical to 2025-09-08"},
            "christchurch": {"url": CCC_URL, "reference_date": "UNVERIFIED, current snapshot as retrieved",
                              "limitations": "Layer is not versioned; cannot infer legal zones on 2026-02-01 from current layer"},
            "satellite_dates": IMAGE_DATES, "frozen_release_declared": "2024-08-20.0",
            "roi_wgs84": ROI,
            "interpretation": "associational descriptive comparison; no causal or spatially corrected regression performed"}
    (out / "provenance.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.download_only:
        print("Download and normalization finished. No BVEI test run.")
        return 0
    frames, quality = [], []
    for city, zones in (("shinagawa", tokyo), ("christchurch", ccc)):
        building_path = args.frozen_root / city / "buildings.parquet.gz"
        metric_path = args.bvei_dir / args.bvei_template.format(city=city)
        result, report = join_city(frozen_buildings(building_path), frozen_bvei(metric_path, city), zones, city)
        result.to_parquet(out / f"{city}_building_zoning.parquet")
        pd.DataFrame(result.drop(columns="geometry")).to_csv(out / f"{city}_building_zoning.csv", index=False)
        frames.append(result)
        quality.append(report)
    pd.DataFrame(quality).to_csv(out / "join_quality.csv", index=False)
    summary, contrasts = aggregate(frames)
    summary.to_csv(out / "zoning_summary.csv", index=False)
    contrasts.to_csv(out / "hypothesis_a.csv", index=False)
    print(pd.DataFrame(quality).to_string(index=False))
    print(contrasts.to_string(index=False))
    print("NOTE: no inferential p-values; BVEI and zones have temporal mismatch caveats.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
