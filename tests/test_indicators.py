"""Independent small-geometry tests for baseline and ring formulas/predicates."""
import numpy as np
import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box,Point
from scripts.baseline_analysis.indicators import compute_indices
from scripts.footprint_inclusion_sensitivity.ring import compute_ring_indices,pair_ring_baseline


def test_baseline_and_ring_same_geometry():
    # Both sources already projected; NDVI represented by point centers.
    b=gpd.GeoDataFrame({'id':['a','b']},geometry=[box(0,0,10,10),box(100,0,110,10)],crs='EPSG:32654')
    n=gpd.GeoDataFrame({'ndvi':[.8,.4,.6]},geometry=[Point(5,5),Point(15,5),Point(105,5)],crs='EPSG:32654')
    baseline=compute_indices(b,n,'EPSG:32654',buffer_radius=20,epsilon=.001)
    assert len(baseline)==2
    assert np.isclose(baseline.loc[0,'BVEI'],.6)
    assert np.isclose(baseline.loc[1,'BVEI'],.6)
    assert np.isclose(baseline.loc[0,'BVII'],100/(.6+.001))
    ring=compute_ring_indices(b,n,'EPSG:32654',radius=20,epsilon=.001)
    assert np.isclose(ring.loc[0,'BVEI_ring'],.4)
    assert np.isnan(ring.loc[1,'BVEI_ring'])  # only center-of-footprint NDVI
    paired=pair_ring_baseline(baseline,ring)
    assert len(paired)==2 and paired.id.tolist()==['a','b']
    assert np.isclose(paired.loc[0,'BVEI_delta'],-.2)


def test_missing_crs_fails_closed():
    b=gpd.GeoDataFrame({'id':['a']},geometry=[box(0,0,10,10)])
    n=gpd.GeoDataFrame({'ndvi':[.5]},geometry=[Point(2,2)],crs='EPSG:32654')
    with pytest.raises(ValueError,match='CRS'):compute_indices(b,n,'EPSG:32654')
    with pytest.raises(ValueError,match='CRS'):compute_ring_indices(b,n,'EPSG:32654')
