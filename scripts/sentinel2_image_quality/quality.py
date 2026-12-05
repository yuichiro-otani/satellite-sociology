"""SS-032/033: replay all nine independently audited Sentinel-2 scenes, no API calls."""
from pathlib import Path
import pandas as pd

SCL_EXCLUDE=(0,1,3,7,8,9,10,11)
SCL_ACCEPT=(2,4,5,6)


def build_quality_table(output_dir,evidence_dir=None):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    evidence=Path(evidence_dir) if evidence_dir else Path(__file__).resolve().parents[2]/"data"
    source=evidence/"imagery_quality_inventory_scl_all_dates.csv"
    if not source.is_file(): raise FileNotFoundError(f"Supply frozen nine-scene SCL audit inventory: {source}")
    audit=pd.read_csv(source)
    required={"city","date","region","scene_id","pixels","excluded_pixels","excluded_pct","acquired"}
    required.update(f"SCL_{i}" for i in range(12))
    if not required.issubset(audit.columns):raise ValueError(f"SCL audit missing: {sorted(required-set(audit))}")
    if len(audit)!=18 or audit.groupby(["city","date"]).size().ne(2).any():
        raise ValueError("Require full 9-date x 2-region (18-row) audit")
    rows=[]
    for _,r in audit.iterrows():
        total=int(r.pixels)
        counts={i:int(r[f"SCL_{i}"]) for i in range(12)}
        if sum(counts.values())!=total:raise ValueError(f"SCL classes don't total pixels for {r.city}/{r.date}/{r.region}")
        excluded=sum(counts[i] for i in SCL_EXCLUDE)
        if excluded!=int(r.excluded_pixels):raise ValueError(f"SCL excluded count discrepancy: {r.city}/{r.date}")
        rows.append({"city":r.city,"date":r.date,"region":r.region,"scene_id":r.scene_id,
             "acquisition_utc":r.acquired,"red_resolution_m":10,"nir_resolution_m":10,"scl_resolution_m":20,
             "scl_pixels_total":total,"scl_accepted_pixels":sum(counts[i] for i in SCL_ACCEPT),
             "scl_accepted_pct":100*sum(counts[i] for i in SCL_ACCEPT)/total,
             "scl_excluded_pixels":excluded,"scl_excluded_pct":100*excluded/total,
             "scl_nodata_0":counts[0],"scl_defective_1":counts[1],
             "scl_cast_shadows_2_kept":counts[2],"scl_shadow_3":counts[3],
             "scl_unclassified_7":counts[7],"scl_cloud_8_9_10":sum(counts[i] for i in (8,9,10)),
             "scl_snow_11":counts[11],"scl_water_6_kept":counts[6],
             "frozen_ndvi_points":pd.NA, 
             "baseline_selection_rule":"season+scene-cloud-metadata+true-color-visual-inspection+recency (no initial SCL threshold)",
             "note":"SCL pixel counts are raster-level; frozen NDVI-point availability is a separate measure"})
    data=pd.DataFrame(rows).sort_values(["city","date","region"])
    data["frozen_ndvi_points"] = data["frozen_ndvi_points"].astype("Int64")
    path=out/"imagery_quality_table.csv"
    data.to_csv(path,index=False)
    return data


def add_frozen_ndvi_counts(table,load_local,city_config,output_dir):
    """Add frozen NDVI point counts without altering source observations."""
    data=table.copy()
    data["frozen_ndvi_points"] = data["frozen_ndvi_points"].astype("Int64")
    for city,cfg in city_config.items():
        for day in cfg["dates"]:
            ndvi=load_local(city,"ndvi",day)
            data.loc[(data.city==city)&(data.date==day),"frozen_ndvi_points"]=int(len(ndvi))
    Path(output_dir).mkdir(parents=True,exist_ok=True)
    data.to_csv(Path(output_dir)/"imagery_quality_table.csv",index=False)
    return data



if __name__=="__main__":
    root=Path(__file__).resolve().parents[2]
    x=build_quality_table(root/"outputs"/"generated"/"quality", root/"data")
    print(x[["city","date","region","scl_accepted_pct","scl_excluded_pct","frozen_ndvi_points"]].to_string(index=False))
