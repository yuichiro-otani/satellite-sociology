"""Load frozen research inputs; no fallback to live API data."""
from pathlib import Path
import geopandas as gpd
import pandas as pd
from .config import CITY_CONFIG


def parquet_path(frozen_root,city,kind,day=None):
    folder=Path(frozen_root)/city
    if kind=="buildings":return folder/"buildings.parquet.gz"
    if kind=="ndvi" and day:return folder/f"ndvi_{day}.parquet.gz"
    raise ValueError("Expected buildings or ndvi with explicit acquisition date")


def load_local(frozen_root,city,kind,day=None):
    p=parquet_path(frozen_root,city,kind,day)
    if not p.is_file():
        raise FileNotFoundError(f"Missing frozen GeoParquet input: {p}. Download the separate archived data package; no API fallback is made.")
    try:
        gdf=gpd.read_parquet(p)
    except ImportError as ex:
        raise ImportError("GeoParquet requires pyarrow. Install requirements.txt in the release environment") from ex
    if gdf.crs is None:
        raise ValueError(f"CRS not recorded for {p}; resolve from original metadata rather than guessing")
    return gdf


def validate_local_cache(frozen_root,dates="all",city_config=CITY_CONFIG):
    rows=[];missing=[]
    for city,cfg in city_config.items():
        use_dates=cfg["dates"] if dates=="all" else [cfg["baseline_date"]]
        for kind,date in [("buildings",None)]+[("ndvi",day) for day in use_dates]:
            p=parquet_path(frozen_root,city,kind,date)
            if not p.is_file():missing.append(str(p));continue
            rows.append({"city":city,"kind":kind,"date":date,"path":str(p),"size_bytes":p.stat().st_size})
    if missing:raise FileNotFoundError("Frozen input package is incomplete:\n"+"\n".join(missing))
    return pd.DataFrame(rows)
