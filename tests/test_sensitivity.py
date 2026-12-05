"""Exercise refactored original notebook summaries on small synthetic observations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import geopandas as gpd
from shapely.geometry import box,Point
from scripts.config import CITY_CONFIG
from scripts.baseline_analysis.indicators import compute_indices
from scripts.sensitivity import run_notebook_sensitivities


def test_original_notebook_sensitivity_tables(monkeypatch):
    # Contrived projected coordinates, with enough observations for rank statistics.
    frames={};cache={}
    for j,(city,cfg) in enumerate(CITY_CONFIG.items()):
        coords=[(300*i,300*j) for i in range(3)]
        buildings=gpd.GeoDataFrame({'id':[f'{city}-{i}' for i in range(3)]},
                    geometry=[box(x,y,x+10,y+10) for x,y in coords],crs=cfg['crs'])
        cache[(city,'buildings',None)]=buildings
        frames[city]={}
        for di,date in enumerate(cfg['dates']):
            ndvi=gpd.GeoDataFrame({'ndvi':[0.2+i*.1+di*.001 for i in range(3)]},
                        geometry=[Point(x+5,y+5) for x,y in coords],crs=cfg['crs'])
            cache[(city,'ndvi',date)]=ndvi
            frames[city][date]=compute_indices(buildings,ndvi,cfg['crs'],50,.001)
    import scripts.analytical_scale_sensitivity.scale_sensitivity as s
    monkeypatch.setattr(s,'load_local',lambda frozen,city,kind,date=None:cache[(city,kind,date)])
    with TemporaryDirectory() as tmp:
        result=run_notebook_sensitivities(frames,Path(tmp),CITY_CONFIG,Path(tmp)/'generated')
        assert len(result['descriptive'])==45
        assert len(result['date_sensitivity'])==9
        assert len(result['epsilon'])==6
        assert len(result['scale_sensitivity'])==6
        assert len(result['scale_rank'])==6
        assert result['baseline_sanity'].N_buildings.tolist()==[3,3]
        assert (Path(tmp)/'generated'/'buffer_rank_correlations.csv').exists()
