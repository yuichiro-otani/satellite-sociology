from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.config import CITY_CONFIG, EPSILON, EPSILONS, BUFFER_RADII_M
from scripts.data import load_local
from scripts.baseline_analysis.indicators import compute_indices

def buffer_sensitivity(frozen_root,city_config,out):
    grouped={}
    for city,cfg in city_config.items():
        builds=load_local(frozen_root,city,'buildings')
        ndvi=load_local(frozen_root,city,'ndvi',cfg['baseline_date'])
        grouped[city]={}
        for radius in BUFFER_RADII_M:
            grouped[city][radius]=compute_indices(builds,ndvi,cfg['crs'],radius,EPSILON)
    summaries=[];ranks=[]
    for city,by_radius in grouped.items():
        for radius,gdf in by_radius.items():
            bvei=gdf.BVEI.dropna()
            summaries.append({'city':city,'buffer_m':radius,'N':len(bvei),
                'BVEI_mean':bvei.mean(),'BVEI_SD':bvei.std(),'BVEI_median':bvei.median(),
                'BVEI_Q1':bvei.quantile(.25),'BVEI_Q3':bvei.quantile(.75),
                'BVEI_IQR':bvei.quantile(.75)-bvei.quantile(.25),
                'BVEI_min':bvei.min(),'BVEI_max':bvei.max(),
                'LBVII_mean':gdf.LBVII.mean(),'LBVII_SD':gdf.LBVII.std()})
        for a,b in combinations(BUFFER_RADII_M,2):
            ga,gb=by_radius[a],by_radius[b]
            if 'id' not in ga or 'id' not in gb:raise ValueError(f'{city}: id is required')
            pair=ga[['id','BVEI','LBVII']].rename(columns={'BVEI':'BVEI_A','LBVII':'LBVII_A'}).merge(
              gb[['id','BVEI','LBVII']].rename(columns={'BVEI':'BVEI_B','LBVII':'LBVII_B'}),
              on='id',how='inner',validate='one_to_one')
            ranks.append({'city':city,'buffer_a_m':a,'buffer_b_m':b,'N':len(pair),
                'Spearman_BVEI':pair.BVEI_A.corr(pair.BVEI_B,method='spearman'),
                'Spearman_LBVII':pair.LBVII_A.corr(pair.LBVII_B,method='spearman')})
    summary=pd.DataFrame(summaries);rank=pd.DataFrame(ranks)
    summary.to_csv(out/'buffer_sensitivity_summary.csv',index=False)
    rank.to_csv(out/'buffer_rank_correlations.csv',index=False)
    return summary,rank

