from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.config import CITY_CONFIG, EPSILON, EPSILONS, BUFFER_RADII_M
from scripts.data import load_local
from scripts.baseline_analysis.indicators import compute_indices

def describe_all_dates(result_gdfs, out):
    rows=[]
    for city,dated in result_gdfs.items():
        for day,gdf in dated.items():
            for variable in ['area','BVEI','VCI','BVII','LBVII']:
                s=gdf[variable].describe()
                rows.append({'city':city,'date':day,'variable':variable,'count':s['count'],
                            'mean':s['mean'],'std':s['std'],'min':s['min'],
                            '25%':s['25%'],'50%':s['50%'],'75%':s['75%'],'max':s['max']})
    result=pd.DataFrame(rows)
    result.to_csv(out/'descriptive_statistics.csv',index=False)
    return result



def baseline_sanity(result_gdfs,city_config,out):
    rows=[]
    for city,cfg in city_config.items():
        gdf=result_gdfs[city][cfg['baseline_date']]
        rows.append({'city':city,'date':cfg['baseline_date'],'N_buildings':len(gdf),
                     'BVEI_mean':gdf.BVEI.mean(),'BVII_mean':gdf.BVII.mean(),
                     'missing_BVEI':int(gdf.BVEI.isna().sum())})
    result=pd.DataFrame(rows)
    result.to_csv(out/'baseline_sanity_check.csv',index=False)
    return result



def baseline_summary_statistics(results, config, output_dir):
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    rows = []
    for city, cfg in config.items():
        g = results[city][cfg['baseline_date']]
        for name in ('BVEI', 'LBVII'):
            x = g[name].dropna()
            rows.append(dict(city=city, indicator=name, N=len(x), mean=x.mean(), SD=x.std(), median=x.median(), IQR=x.quantile(.75)-x.quantile(.25), min=x.min(), max=x.max()))
    table = pd.DataFrame(rows)
    table.to_csv(out/'table1_baseline_statistics.csv',index=False)
    return table
