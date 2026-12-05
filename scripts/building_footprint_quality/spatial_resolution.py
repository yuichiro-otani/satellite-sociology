from pathlib import Path
import pandas as pd

def small_footprint_diagnostic(result_gdfs,city_config,output_dir):
    """Resolution-scale area counts are risk indicators, NOT proof of mixed pixels."""
    rows=[]
    for city,cfg in city_config.items():
        g=result_gdfs[city][cfg["baseline_date"]].to_crs(cfg["crs"])
        a=g.geometry.area
        rows.append({"city":city,"date":cfg["baseline_date"],"buildings_n":len(g),
                     "area_less_100m2_n":int((a<100).sum()),"area_less_100m2_pct":float(100*(a<100).mean()),
                     "area_less_400m2_n":int((a<400).sum()),"area_less_400m2_pct":float(100*(a<400).mean()),
                     "bvei_missing_n":int(g.BVEI.isna().sum()),
                     "note":"area thresholds (10m or 20m pixel area) are heuristics only; no fractional coverage quantified"})
    x=pd.DataFrame(rows)
    Path(output_dir).mkdir(parents=True,exist_ok=True)
    x.to_csv(Path(output_dir)/"quality_small_buildings.csv",index=False)
    return x

