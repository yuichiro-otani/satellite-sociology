"""Orchestrate baseline statistics and Sections 3.3.1–3.3.3."""
from pathlib import Path
from .config import CITY_CONFIG
from scripts.baseline_analysis.statistics import describe_all_dates, baseline_sanity
from scripts.image_date_sensitivity.date_sensitivity import date_stability
from scripts.analytical_scale_sensitivity.scale_sensitivity import buffer_sensitivity
from scripts.indicator_specification_sensitivity.indicator_sensitivity import negative_bvei, epsilon_sensitivity

def run_notebook_sensitivities(result_gdfs,frozen_root,city_config=CITY_CONFIG,output_dir='outputs/generated/sensitivity'):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    # Date-stability results require all nine dates. This is deliberate.
    for city,cfg in city_config.items():
        if set(result_gdfs[city])!=set(cfg['dates']):
            raise ValueError('Full date sensitivity needs all nine frozen acquisition dates; run scope=all')
    d=describe_all_dates(result_gdfs,out)
    dates,date_ranks=date_stability(result_gdfs,city_config,out)
    negatives=negative_bvei(result_gdfs,city_config,out)
    eps=epsilon_sensitivity(result_gdfs,city_config,out)
    scales,scale_ranks=buffer_sensitivity(frozen_root,city_config,out)
    sanity=baseline_sanity(result_gdfs,city_config,out)
    return {'descriptive':d,'date_sensitivity':dates,'date_rank':date_ranks,
            'negative':negatives,'epsilon':eps,'scale_sensitivity':scales,
            'scale_rank':scale_ranks,'baseline_sanity':sanity}

