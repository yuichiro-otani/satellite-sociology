from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.config import CITY_CONFIG, EPSILON, EPSILONS, BUFFER_RADII_M
from scripts.data import load_local
from scripts.baseline_analysis.indicators import compute_indices

def date_stability(result_gdfs, city_config, out):
    distribution_rows=[];rank_rows=[]
    for city,cfg in city_config.items():
        day=cfg['baseline_date'];baseline=result_gdfs[city][day]['BVEI']
        for date,gdf in result_gdfs[city].items():
            x=gdf['BVEI']
            iqr=lambda t:t.quantile(.75)-t.quantile(.25)
            distribution_rows.append({'city':city,'date':date,'baseline_date':day,
                 'mean':x.mean(),'mean_diff_vs_baseline':x.mean()-baseline.mean(),
                 'SD':x.std(),'SD_diff_vs_baseline':x.std()-baseline.std(),
                 'median':x.median(),'median_diff_vs_baseline':x.median()-baseline.median(),
                 'IQR':iqr(x),'IQR_diff_vs_baseline':iqr(x)-iqr(baseline)})
            pair=pd.concat([baseline.rename('baseline'),x.rename('alternative')],axis=1).dropna()
            rank_rows.append({'city':city,'date':date,'baseline_date':day,'N':len(pair),
                'Spearman_rho':pair.baseline.corr(pair.alternative,method='spearman')})
    distribution=pd.DataFrame(distribution_rows);ranking=pd.DataFrame(rank_rows)
    distribution.to_csv(out/'bvei_distribution_stability.csv',index=False)
    ranking.to_csv(out/'bvei_spearman_stability.csv',index=False)
    return distribution,ranking

