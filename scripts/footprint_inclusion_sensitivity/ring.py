"""Ring-only BVEI preserving the archived manuscript computation.

The original ring code uses `contains` for the polygon-minus-footprint geometry,
whereas the baseline uses `intersects`.  Keep this documented distinction because
boundary points may be assigned differently; do not silently harmonize it.
"""
from __future__ import annotations
import geopandas as gpd
import numpy as np
import pandas as pd
from scripts.baseline_analysis.indicators import identify_ndvi_column


def compute_ring_indices(buildings, ndvi, crs, radius=50, epsilon=0.001):
    if buildings.crs is None or ndvi.crs is None:
        raise ValueError("CRS is missing")
    if "id" not in buildings.columns:
        raise ValueError("Building ID is missing")
    if buildings.id.isna().any() or buildings.id.duplicated().any():
        raise ValueError("Building IDs must be unique and non-null")
    if radius <= 0 or epsilon <= 0:
        raise ValueError("Ring radius and epsilon must be positive")
    b=buildings[["id","geometry"]].to_crs(crs).reset_index(drop=True)
    n=ndvi.to_crs(crs).reset_index(drop=True)
    col=identify_ndvi_column(n)
    outer=b.geometry.buffer(radius)
    rings=gpd.GeoDataFrame(geometry=outer.difference(b.geometry), crs=crs)
    joined=gpd.sjoin(rings, n[[col,"geometry"]],how="left",predicate="contains")
    grouped=joined.groupby(level=0)[col]
    means=grouped.mean().reindex(b.index)
    counts=grouped.count().reindex(b.index,fill_value=0)
    result=pd.DataFrame({"id":b.id.to_numpy(), "area":b.geometry.area.to_numpy(),
                         "BVEI_ring":means.to_numpy(),"ring_pixel_count":counts.to_numpy()})
    result["LBVII_ring"]=np.log(result["area"]/(result["BVEI_ring"].clip(lower=0)+epsilon))
    return result


def pair_ring_baseline(baseline, ring):
    """Pair by stable building ID, preserving baseline row order and strict cardinality."""
    needed={"id","BVEI","LBVII","area"}
    if not needed.issubset(baseline.columns):
        raise ValueError(f"Missing baseline columns: {needed-set(baseline.columns)}")
    if baseline.id.duplicated().any() or baseline.id.isna().any():
        raise ValueError("Baseline IDs must be unique and non-null")
    pair=baseline[["id","BVEI","LBVII","area"]].merge(
        ring[["id","BVEI_ring","LBVII_ring","ring_pixel_count"]],on="id",how="left",validate="one_to_one")
    if len(pair)!=len(baseline) or pair.ring_pixel_count.isna().any():
        raise ValueError("Ring and baseline observation IDs do not match")
    pair["BVEI_delta"]=pair.BVEI_ring-pair.BVEI
    pair["LBVII_delta"]=pair.LBVII_ring-pair.LBVII
    return pair


def ring_summary(pair, city):
    return {"city":city,"N":len(pair),"N_valid_ring":int(pair.BVEI_ring.notna().sum()),
            "N_missing_ring":int(pair.BVEI_ring.isna().sum()),
            "BVEI_original_mean":float(pair.BVEI.mean()),"BVEI_ring_mean":float(pair.BVEI_ring.mean()),
            "BVEI_delta_mean":float(pair.BVEI_delta.mean()),
            "BVEI_delta_median":float(pair.BVEI_delta.median()),
            "BVEI_Spearman":float(pair.BVEI.corr(pair.BVEI_ring,method="spearman")),
            "LBVII_original_mean":float(pair.LBVII.mean()),"LBVII_ring_mean":float(pair.LBVII_ring.mean()),
            "LBVII_Spearman":float(pair.LBVII.corr(pair.LBVII_ring,method="spearman"))}
