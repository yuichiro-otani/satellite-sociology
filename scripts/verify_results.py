#!/usr/bin/env python3
"""Validate analytical CSV results against the December 4 manuscript.

Supports archived reference results and newly generated analytical outputs.
This command validates selected numerical results but does not itself
rerun GeoParquet processing.
"""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import pandas as pd
from scripts.validation import (
    EXPECTED_BUILDING_COUNTS,EXPECTED_BVEI,EXPECTED_RING_BVEI,
    EXPECTED_MORAN_BVEI,EXPECTED_ZONING_DIFFERENCE,assert_close)


def audit(root, generated=False):
    root=Path(root); checks=[]
    generated_paths = {
        "outputs/tables/baseline_sanity_check.csv":
            "baseline/baseline_sanity_check.csv",
        "outputs/tables/ring_buffer_summary.csv":
            "ring/ring_buffer_summary.csv",
        "outputs/spatial_robustness/moran_comparison.csv":
            "moran/moran_comparison.csv",
        "outputs/spatial_robustness/roi_contrasts.csv":
            "roi/roi_contrasts.csv",
        "outputs/zoning_reference_results/table10_reproduced.csv":
            "zoning/table10_reproduced.csv",
        "outputs/spatial_robustness/imagery_quality_table.csv":
            "image_quality_and_boundary/quality/imagery_quality_table.csv",
    }

    def add(name,location,work):
        path=root/(generated_paths[location] if generated else location)
        if not path.is_file():
            checks.append({"name":name,"status":"MISSING","detail":str(path)})
            return
        try:
            work(pd.read_csv(path))
            checks.append({"name":name,"status":"PASS","detail":str(path)})
        except Exception as exc:
            checks.append({"name":name,"status":"FAIL","detail":f"{path}: {exc}"})
    def baseline(d):
        for city,n in EXPECTED_BUILDING_COUNTS.items():
            x=d.set_index('city').loc[city]
            assert int(x.N_buildings)==n
            assert_close(float(x.BVEI_mean),EXPECTED_BVEI[city])
    def ring(d):
        for city,n in EXPECTED_BUILDING_COUNTS.items():
            x=d.set_index('city').loc[city]
            assert int(x.N)==n and int(x.N_missing_ring)==0
            assert_close(float(x.BVEI_ring_mean),EXPECTED_RING_BVEI[city])
    def moran(d):
        assert len(d)==4
        for city in EXPECTED_BUILDING_COUNTS:
            x=d[(d.city==city)&(d.metric=='BVEI')].iloc[0]
            assert_close(float(x.I_full50),EXPECTED_MORAN_BVEI[city])
            assert_close(float(x.I_ring50), {"shinagawa":0.909525,"christchurch":0.924981}[city])
        cc=d[(d.city=="christchurch")&(d.metric=="LBVII")].iloc[0]
        # Manuscript Table 9: display-rounded subtraction, not raw-value delta.
        assert round(float(cc.I_ring50),6)==0.509027
        assert round(float(cc.I_full50),6)==0.510954
        assert round(float(round(float(cc.I_ring50),6)-round(float(cc.I_full50),6)),6)==-0.001927
    def roi(d):
        assert len(d)==14 and d.roi_id.nunique()==7
        x=d[d.metric=='BVEI']; assert (x.ch_minus_sh_mean>0).all()
        assert_close(float(x[x.roi_id=='original_frozen'].ch_minus_sh_mean.iloc[0]),.145820)
        east=d[(d.metric=='LBVII')&(d.roi_id=='east_3km')].iloc[0]
        assert_close(float(east.ch_minus_sh_mean),0.016244)
    def zone(d):
        for city in EXPECTED_BUILDING_COUNTS:
            x=d.set_index('city').loc[city]
            assert int(x.n_all)==EXPECTED_BUILDING_COUNTS[city]
            assert_close(float(x.full_difference),EXPECTED_ZONING_DIFFERENCE[city])
    def quality(d):
        assert len(d)==18
        for city,day,target in [('shinagawa','2025-09-08',99.6997),('christchurch','2026-02-01',99.96)]:
            z=d[(d.city==city)&(d.date==day)&(d.region=='ROI')].iloc[0]
            if abs(float(z.scl_accepted_pct)-target)>0.00006:raise AssertionError(f'{city} SCL percent mismatch')
    add('Baseline counts and BVEI','outputs/tables/baseline_sanity_check.csv',baseline)
    add('Ring-buffer results','outputs/tables/ring_buffer_summary.csv',ring)
    add('Moran baseline and ring','outputs/spatial_robustness/moran_comparison.csv',moran)
    add('Seven ROI configurations','outputs/spatial_robustness/roi_contrasts.csv',roi)
    add('Zoning Table 10','outputs/zoning_reference_results/table10_reproduced.csv',zone)
    add('Nine-scene SCL audit','outputs/spatial_robustness/imagery_quality_table.csv',quality)
    return checks


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--reference-root',type=Path,
                      help='Archived release root containing its outputs directory')
    mode.add_argument('--generated-root',type=Path,
                      help='Newly generated analytical output directory')
    p.add_argument('--out',default=None,type=Path)
    args=p.parse_args(argv)
    generated=args.generated_root is not None
    root=args.generated_root if generated else args.reference_root
    checks=audit(root, generated=generated)
    for c in checks:print(f'{c["status"]:7} {c["name"]} — {c["detail"]}')
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps({'type':('generated_results_consistency' if generated else 'archived_reference_consistency_only'),'checks':checks},indent=2)+'\n',encoding='utf8')
    return 0 if all(c['status']=='PASS' for c in checks) else 1
if __name__=='__main__':raise SystemExit(main())
