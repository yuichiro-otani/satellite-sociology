"""SS-027--031: fixed-sample, within-frozen-coverage ROI sensitivity.

Use from the Satellite Sociology notebook. This module performs NO network requests
and NEVER modifies frozen GeoParquet or results in memory.
"""
from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import box, Point

# Pre-specified, do not retune after inspecting results.
WINDOWS = (
    ("original_frozen", None, 0, 0),
    ("center_4km", 4000, 0, 0),
    ("center_3km", 3000, 0, 0),
    ("north_3km", 3000, 0, 750),
    ("south_3km", 3000, 0, -750),
    ("east_3km", 3000, 750, 0),
    ("west_3km", 3000, -750, 0),
)
METRICS = ("BVEI", "LBVII")
DESIGN = {
    "version": "SS027_038_20261119_v1",
    "reference": "original_frozen",
    "window": "original WGS84 bbox polygon; centered 4km and 3km squares; four 3km squares shifted 750m",
    "selection_anchor": "building polygon WGS84 bounding-box southwest corner, transformed to local projected CRS",
    "sample": "baseline acquisition only, existing frozen building footprints and full-50m-buffer BVEI/LBVII",
    "coverage": "all alternatives must be wholly inside original ROI; do not extrapolate to unsampled 7km window",
    "park": "Christchurch: report all buildings and 50m park-adjacent buildings excluded",
    "comparison": "matched ROI names between cities; within-city deviations from original frozen",
    "caveat": "a composition/placement sensitivity, NOT an NDVI recomputation or citywide probability sample",
}


def make_windows(cfg: dict, city: str) -> gpd.GeoDataFrame:
    s, w, n, e = cfg["bbox"]
    polygon = gpd.GeoSeries([box(w, s, e, n)], crs="EPSG:4326").to_crs(cfg["crs"]).iloc[0]
    cx, cy = polygon.centroid.x, polygon.centroid.y
    out = []
    for name, size_m, dx, dy in WINDOWS:
        if size_m is None:
            poly = polygon
        else:
            half = size_m / 2.0
            poly = box(cx + dx - half, cy + dy - half, cx + dx + half, cy + dy + half)
            if not polygon.buffer(0.02).covers(poly):
                raise ValueError(
                    f"{city}: {name} exceeds original frozen ROI; do NOT use it without expanded data."
                )
        out.append({"city": city, "roi_id": name, "size_m": size_m or np.nan,
                    "shift_east_m": dx, "shift_north_m": dy, "roi_area_km2": poly.area / 1e6,
                    "geometry": poly})
    return gpd.GeoDataFrame(out, geometry="geometry", crs=cfg["crs"])


def selection_points(gdf: gpd.GeoDataFrame, crs: str) -> gpd.GeoSeries:
    """Southwestern corner of WGS84 footprint envelope (the available API SQL anchor)."""
    geo_wgs = gdf.to_crs("EPSG:4326")
    b = geo_wgs.geometry.bounds
    points = gpd.GeoSeries(gpd.points_from_xy(b.minx, b.miny), crs="EPSG:4326", index=gdf.index)
    return points.to_crs(crs)


def _read_park_flags(path: Path, buildings: gpd.GeoDataFrame) -> np.ndarray:
    if not path.is_file():
        raise FileNotFoundError(f"Park flags missing: {path}")
    flags = pd.read_csv(path, usecols=["building_id", "buffer50_intersects_park"])
    if flags["building_id"].duplicated().any():
        raise ValueError("Park flags have duplicate building_id")
    lookup = flags.set_index("building_id")["buffer50_intersects_park"]
    ids = buildings["id"].astype(str)
    hit = ids.map(lookup)
    if hit.isna().any():
        raise ValueError(f"Park flags do not match all frozen building IDs: {hit.isna().sum()}")
    return hit.astype(bool).to_numpy()


def prepare_roi(city_config: dict) -> pd.DataFrame:
    rows=[]
    for city,cfg in city_config.items():
        g=make_windows(cfg,city)
        for _,r in g.drop(columns=["geometry"]).iterrows(): rows.append(r.to_dict())
    return pd.DataFrame(rows)


def _stats(city, roi_id, park_policy, metric, values, selected_n, total_n, park_affected_n):
    s = pd.to_numeric(values, errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
    return {"city":city,"roi_id":roi_id,"park_policy":park_policy,"metric":metric,
            "building_n":int(selected_n),"frozen_total_n":int(total_n),
            "fraction_of_frozen_pct":100*selected_n/total_n,
            "park_exposed_in_selected_n":int(park_affected_n) if park_affected_n is not None else np.nan,
            "valid_n":int(s.size),"mean":float(s.mean()),"median":float(s.median()),
            "std":float(s.std()),"q05":float(s.quantile(.05)),"q25":float(s.quantile(.25)),
            "q75":float(s.quantile(.75)),"q95":float(s.quantile(.95))}


def run_roi_analysis(result_gdfs: dict, city_config: dict, output_dir: str|Path,
                     evidence_dir: str|Path|None=None, *, park_geojson=None):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    evidence=Path(evidence_dir) if evidence_dir is not None else Path(__file__).resolve().parents[2] / "data"
    all_rows=[];composition=[];overlaps=[];geo=[];lookup={}
    for city,cfg in city_config.items():
        day=cfg["baseline_date"]
        if city not in result_gdfs or day not in result_gdfs[city]:
            raise KeyError(f"result_gdfs[{city!r}][{day!r}] is missing. Run notebook baseline first.")
        frozen=result_gdfs[city][day].copy()
        if frozen.crs is None: raise ValueError(f"{city}: CRS missing in frozen results")
        if "id" not in frozen.columns or frozen["id"].duplicated().any():
            raise ValueError(f"{city}: persistent unique Overture id is required")
        for metric in METRICS:
            if metric not in frozen.columns: raise KeyError(f"{city}: {metric} not in existing result_gdfs")
        frozen=frozen.to_crs(cfg["crs"])
        windows=make_windows(cfg,city)
        geo.append(windows.to_crs("EPSG:4326"))
        anchors=selection_points(frozen,cfg["crs"])
        park = None
        if city == "christchurch":
            if park_geojson is not None:
                from scripts.building_footprint_quality.footprint_and_park_quality import get_park_polygons, roi_polygon
                from shapely.ops import unary_union
                parks, _ = get_park_polygons(out, str(park_geojson))
                parks = parks.to_crs(cfg["crs"])
                parks = parks.loc[parks.geometry.intersects(roi_polygon(city, parks.crs))]
                if parks.empty: raise ValueError("No frozen park polygons intersect ROI")
                if (~frozen.geometry.is_valid).any(): raise ValueError("Invalid building geometry")
                park = frozen.geometry.buffer(50).intersects(unary_union(parks.geometry.tolist())).to_numpy()
                pd.DataFrame({"building_id": frozen.id.astype(str), "buffer50_intersects_park": park}).to_csv(out/"hagley_park_building_flags.csv", index=False)
            else:
                # Explicit archived-input compatibility for independent module users/tests.
                park=_read_park_flags(evidence/"ss024_hagley_park_building_flags.csv",frozen)
        original_ids=frozen["id"].astype(str).to_numpy()
        sets={}
        for _,reg in windows.iterrows():
            if reg.roi_id == "original_frozen":
                mask=np.ones(len(frozen),dtype=bool)
            else:
                mask=np.array([reg.geometry.covers(p) for p in anchors],dtype=bool)
            ids=set(original_ids[mask]);sets[reg.roi_id]=ids
            if len(ids)<100:
                raise ValueError(f"Too few buildings for {city} {reg.roi_id}: {len(ids)}")
            active_policies=[("all",mask)]
            if park is not None:
                active_policies.append(("exclude_park_50m",mask & ~park))
            for policy,policy_mask in active_policies:
                n=int(policy_mask.sum())
                affected=int((park & policy_mask).sum()) if park is not None else None
                for metric in METRICS:
                    all_rows.append(_stats(city,reg.roi_id,policy,metric,
                                           frozen.loc[policy_mask,metric],n,len(frozen),affected))
            composition.append({"city":city,"roi_id":reg.roi_id,"area_km2":reg.roi_area_km2,
                                "building_n":int(mask.sum()),"share_frozen_pct":float(100*mask.mean()),
                                "building_density_per_km2":int(mask.sum())/reg.roi_area_km2,
                                "area_median_m2":float(frozen.loc[mask,"area"].median()) if "area" in frozen else np.nan,
                                "park_buffer_exposed_n":int((mask & park).sum()) if park is not None else np.nan,
                                "selection_rule":"full frozen" if reg.roi_id=="original_frozen" else "bounds southwest within window"})
        for a,b in combinations(sets,2):
            joint=len(sets[a]&sets[b]);union=len(sets[a]|sets[b]);
            overlaps.append({"city":city,"roi_a":a,"roi_b":b,"shared_buildings_n":joint,
                             "union_buildings_n":union,"jaccard":joint/union})
        lookup[city]=frozen
    summary=pd.DataFrame(all_rows)
    comp=pd.DataFrame(composition)
    pairs=pd.DataFrame(overlaps)
    windows_geo=pd.concat(geo,ignore_index=True)
    windows_geo=gpd.GeoDataFrame(windows_geo,geometry="geometry",crs="EPSG:4326")
    # Only compare same window and original park-inclusive population: neutral across the two cities.
    cross=[]
    for (rid,metric),d in summary.query("park_policy == 'all'").groupby(["roi_id","metric"]):
        row=d.set_index("city")
        if not {"christchurch","shinagawa"}.issubset(row.index): raise ValueError("Both cities required")
        cross.append({"roi_id":rid,"metric":metric,
                      "ch_minus_sh_mean":float(row.loc["christchurch","mean"]-row.loc["shinagawa","mean"]),
                      "ch_minus_sh_median":float(row.loc["christchurch","median"]-row.loc["shinagawa","median"]),
                      "n_shinagawa":int(row.loc["shinagawa","building_n"]),
                      "n_christchurch":int(row.loc["christchurch","building_n"])})
    contrasts=pd.DataFrame(cross)
    for metric in METRICS:
        base=contrasts.loc[(contrasts.roi_id=="original_frozen")&(contrasts.metric==metric),"ch_minus_sh_mean"]
        assert len(base)==1
        contrasts.loc[contrasts.metric==metric,"delta_vs_original_mean_contrast"]=contrasts.loc[contrasts.metric==metric,"ch_minus_sh_mean"]-float(base.iloc[0])
    data={"summary":summary,"contrasts":contrasts,"composition":comp,"overlaps":pairs,"windows":windows_geo,"frozen":lookup}
    for name in ("summary","contrasts","composition","overlaps"):
        out/f"roi_{name}.csv"
        data[name].to_csv(out / ("roi_sensitivity.csv" if name=="summary" else f"roi_{name}.csv"),index=False)
    windows_geo.to_file(out/"roi_windows.geojson",driver="GeoJSON")
    (out/"roi_spec.json").write_text(json.dumps(DESIGN,ensure_ascii=False,indent=2),encoding="utf-8")
    return data
