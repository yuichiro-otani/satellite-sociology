"""Sections 3.2.3 and 3.3.4 / Appendix C.1: component and ring-support tables.

The original decomposition script retains its sample-variance output. Table 13
reports population variance (ddof=0), explicitly computed here. No causal attribution.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.lbvii_decomposition.lbvii_decomposition import read_components, get_variance_row, summarize_city
from scripts.config import CITY_CONFIG, EPSILON

def build_ring_and_component_tables(evidence_dir, output_dir, city_config=CITY_CONFIG):
    evidence=Path(evidence_dir); out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    means=[]; shares=[]; absolute=[]; ring=[]
    for city in city_config:
        d=read_components(evidence/f'ring_buffer_{city}.csv',city,EPSILON)
        if city in ('shinagawa','christchurch') and len(d)!={'shinagawa':67402,'christchurch':28209}[city]:
            raise ValueError(f'{city}: different frozen building count')
        if max(d.reconstruction_error.abs().max(),d.ring_reconstruction_error.abs().max())>=1e-9:
            raise ValueError(f'{city}: component reconstruction mismatch')
        means.append(summarize_city(d))
        for spec in ('original','ring'):
            shares.append(get_variance_row(d,spec))
        u=d.area_component.to_numpy(); g=d.exposure_component.to_numpy()
        a=float(np.var(u,ddof=0)); b=float(np.var(g,ddof=0)); cov=float(2*np.mean((u-u.mean())*(g-g.mean())))
        total=float(np.var(u+g,ddof=0))
        if not np.isclose(total,a+b+cov): raise ArithmeticError('Variance identity failed')
        absolute.append(dict(city=city,var_U=a,var_G=b,twice_covariance=cov,total=total))
        delta=d.BVEI_ring-d.BVEI
        ring.append(dict(city=city,N=len(d),full_BVEI_mean=d.BVEI.mean(),ring_BVEI_mean=d.BVEI_ring.mean(),delta_mean=delta.mean(),BVEI_spearman=d.BVEI.corr(d.BVEI_ring,method='spearman'),q95_abs_BVEI_delta=delta.abs().quantile(.95),q99_abs_BVEI_delta=delta.abs().quantile(.99),full_LBVII_mean=d.LBVII.mean(),ring_LBVII_mean=d.LBVII_ring.mean(),LBVII_spearman=d.LBVII.corr(d.LBVII_ring,method='spearman')))
    outputs={key:pd.DataFrame(value) for key,value in [('component_means',means),('component_variance_shares',shares),('table13_population_variance',absolute),('ring_sensitivity',ring)]}
    for key, frame in outputs.items(): frame.to_csv(out/f'{key}.csv',index=False)
    return outputs
