#!/usr/bin/env python3
"""Reproduce manuscript Table 10 and Christchurch zoning-vintage sensitivity.

Input: outputs/generated/zoning/results/{city}_building_zoning.csv created by
scripts.land_use_zoning.zoning. This postprocessing step does NOT reconstruct past
GIS legal status or test zoning's causal effect.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd

CITIES=("shinagawa","christchurch")
FIELDS=("id","zone_group","BVEI","BVEI_ring")
ACQUISITION_DATE="2026-02-01"


def validate_and_summarize(result_dir:Path):
    summaries=[]
    full={}
    for city in CITIES:
        source=result_dir/f"{city}_building_zoning.csv"
        df=pd.read_csv(source,low_memory=False,dtype={"id":"string","zone_id":"string"})
        required=set(FIELDS)
        if city=="christchurch":required|={"zone_id","CreateDate","LastEditDate"}
        if not required.issubset(df.columns):raise ValueError(f"Missing columns in {source}: {sorted(required-set(df))}")
        if df.id.isna().any() or df.id.duplicated().any():raise ValueError(f"Missing/duplicated IDs: {source}")
        full[city]=df
        subset=df[df.zone_group.isin(["Residential","Commercial"])].copy()
        g=subset.groupby("zone_group")
        r,c=g.get_group("Residential"),g.get_group("Commercial")
        summaries.append({"city":city,"n_all":len(df),"n_zone_matched":df.zone_group.notna().sum(),"n_residential":len(r),"n_commercial":len(c),"residential_full":r.BVEI.mean(),"commercial_full":c.BVEI.mean(),"full_difference":r.BVEI.mean()-c.BVEI.mean(),"residential_ring":r.BVEI_ring.mean(),"commercial_ring":c.BVEI_ring.mean(),"ring_difference":r.BVEI_ring.mean()-c.BVEI_ring.mean()})
    cc=full['christchurch']
    cutoff=int(pd.Timestamp(ACQUISITION_DATE,tz='UTC').timestamp()*1000)
    created=pd.to_numeric(cc.CreateDate,errors='coerce')
    edited=pd.to_numeric(cc.LastEditDate,errors='coerce')
    flagged=(created>cutoff)|(edited>cutoff)
    rem=cc.loc[flagged]
    analyzable=cc.loc[cc.zone_group.isin(["Residential","Commercial"]) & ~flagged]
    rg=analyzable.groupby('zone_group')
    rr,cr=rg.get_group('Residential'),rg.get_group('Commercial')
    vintage={"city":"christchurch","acquisition_date":ACQUISITION_DATE,"n_flagged_buildings":len(rem),"n_flagged_zones":rem.zone_id.nunique(),"n_flagged_analyzed":rem.zone_group.isin(["Residential","Commercial"]).sum(),"n_flagged_residential":(rem.zone_group=='Residential').sum(),"n_flagged_commercial":(rem.zone_group=='Commercial').sum(),"full_difference_after_exclusion":rr.BVEI.mean()-cr.BVEI.mean(),"ring_difference_after_exclusion":rr.BVEI_ring.mean()-cr.BVEI_ring.mean(),"note":"GIS timestamps are not legal effective dates"}
    return pd.DataFrame(summaries),pd.DataFrame([vintage])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-dir',type=Path,default=Path('outputs/generated/zoning/results'))
    p.add_argument('--out-dir',type=Path,default=Path('outputs/generated/zoning_tables'))
    args=p.parse_args()
    summary, vintage=validate_and_summarize(args.input_dir)
    args.out_dir.mkdir(parents=True,exist_ok=True)
    summary.to_csv(args.out_dir/'table10_reproduced.csv',index=False)
    vintage.to_csv(args.out_dir/'christchurch_vintage_reproduced.csv',index=False)
    print(summary.to_string(index=False,float_format=lambda x:f'{x:.6f}'))
    print(vintage.to_string(index=False,float_format=lambda x:f'{x:.6f}'))
    assert dict(zip(summary.city,summary.n_all))=={'shinagawa':67402,'christchurch':28209}
    assert (int(vintage.iloc[0].n_flagged_buildings),int(vintage.iloc[0].n_flagged_zones),int(vintage.iloc[0].n_flagged_analyzed))==(616,20,610)
    assert round(float(vintage.iloc[0].full_difference_after_exclusion),6)==0.147715
    assert round(float(vintage.iloc[0].ring_difference_after_exclusion),6)==0.146635
    return 0

if __name__=='__main__':raise SystemExit(main())
