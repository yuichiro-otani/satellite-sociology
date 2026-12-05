"""Baseline BVEI/BVII/LBVII from the original study notebook.

The baseline uses footprint-inclusive polygon buffering and GeoPandas `intersects`.
Spatial join includes NDVI *point* geometries; the frozen observations are pixel centers.
The VCI legacy column is kept for backwards compatibility, not a manuscript result.
"""
from __future__ import annotations
import geopandas as gpd
import numpy as np


def identify_ndvi_column(gdf):
    if "ndvi" in gdf.columns:
        return "ndvi"
    if "value" in gdf.columns:
        return "value"
    candidates = [c for c in gdf.columns if c != "geometry"]
    if not candidates:
        raise ValueError("No NDVI/value column found")
    return candidates[0]


def compute_indices(buildings, ndvi, project_crs, buffer_radius=50, epsilon=0.001):
    """Return a new GeoDataFrame; never mutate frozen inputs."""
    if buildings.crs is None or ndvi.crs is None:
        raise ValueError("CRS is missing: assign the source CRS explicitly before analysis")
    if buffer_radius < 0 or epsilon <= 0:
        raise ValueError("buffer_radius must be >= 0 and epsilon > 0")
    buildings = buildings.copy().to_crs(project_crs)
    ndvi = ndvi.copy().to_crs(project_crs)
    buildings["area"] = buildings.geometry.area
    buffered = buildings[["geometry"]].copy()
    buffered["geometry"] = buffered.geometry.buffer(buffer_radius)
    ndvi_col = identify_ndvi_column(ndvi)
    joined = gpd.sjoin(buffered, ndvi[[ndvi_col,"geometry"]],how="left",predicate="intersects")
    means = joined.groupby(level=0)[ndvi_col].mean()
    buildings["ndvi_mean"] = means.reindex(buildings.index)
    buildings["ndvi_missing"] = buildings["ndvi_mean"].isna()
    buildings["BVEI"] = buildings["ndvi_mean"]
    buildings["VCI"] = buildings["BVEI"] - buildings["BVEI"].mean()
    positive = buildings["BVEI"].clip(lower=0)
    buildings["BVII"] = buildings["area"] / (positive + epsilon)
    buildings["LBVII"] = np.log(buildings["BVII"])
    return buildings
