#!/usr/bin/env python3
"""Reproduce the manuscript from staged frozen inputs without live downloads."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from scripts.workflow import run_reproduction


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root",default=".",type=Path)
    p.add_argument("--frozen-root",type=Path)
    p.add_argument("--evidence-dir",type=Path)
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--scope",choices=["baseline","all"],default="all")
    p.add_argument("--moran-permutations",type=int,default=999)
    for part in ("roi","quality","moran","figures","zoning","native-rasters"):
        p.add_argument(f"--skip-{part}",action="store_true")
    a=p.parse_args(argv)
    parts=run_reproduction(a.project_root,a.frozen_root,a.evidence_dir,a.output_dir,a.scope,a.moran_permutations,
        include_roi=not a.skip_roi,include_quality=not a.skip_quality,include_moran=not a.skip_moran,
        include_figures=not a.skip_figures,include_zoning=not a.skip_zoning,include_native_rasters=not a.skip_native_rasters)
    print("Completed components:",", ".join(parts))
    return 0
if __name__=="__main__": raise SystemExit(main())
