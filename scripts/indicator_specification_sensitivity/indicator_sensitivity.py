from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.config import CITY_CONFIG, EPSILON, EPSILONS, BUFFER_RADII_M
from scripts.data import load_local
from scripts.baseline_analysis.indicators import compute_indices

def negative_bvei(result_gdfs,city_config,out):
    rows=[]
    for city,cfg in city_config.items():
        bvei=result_gdfs[city][cfg['baseline_date']]['BVEI'];n=bvei.notna().sum()
        rows.append({'city':city,'date':cfg['baseline_date'],'N':int(n),
                     'BVEI_lt_0':int((bvei<0).sum()),'BVEI_lt_0_pct':(bvei<0).sum()/n*100,
                     'BVEI_le_0':int((bvei<=0).sum()),'BVEI_le_0_pct':(bvei<=0).sum()/n*100,
                     'BVEI_min':bvei.min(),'BVEI_mean':bvei.mean(),'BVEI_median':bvei.median()})
    result=pd.DataFrame(rows);result.to_csv(out/'negative_bvei_diagnostic.csv',index=False);return result



def epsilon_sensitivity(result_gdfs,city_config,out):
    rows=[]
    for city,cfg in city_config.items():
        gdf=result_gdfs[city][cfg['baseline_date']]
        bvei_positive=gdf['BVEI'].clip(lower=0)
        baseline=np.log(gdf['area']/(bvei_positive+EPSILON))
        for eps in EPSILONS:
            bvii=gdf['area']/(bvei_positive+eps)
            lbvii=np.log(bvii)
            rows.append({'city':city,'date':cfg['baseline_date'],'epsilon':eps,
                 'BVII_mean':bvii.mean(),'LBVII_mean':lbvii.mean(),
                 'LBVII_SD':lbvii.std(),'LBVII_median':lbvii.median(),
                 'LBVII_Q1':lbvii.quantile(.25),'LBVII_Q3':lbvii.quantile(.75),
                 'LBVII_IQR':lbvii.quantile(.75)-lbvii.quantile(.25),
                 'LBVII_min':lbvii.min(),'LBVII_max':lbvii.max(),
                 'Spearman_vs_epsilon_0_001':pd.Series(lbvii).corr(pd.Series(baseline),method='spearman')})
    result=pd.DataFrame(rows);result.to_csv(out/'epsilon_sensitivity.csv',index=False);return result

