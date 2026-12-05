#!/usr/bin/env python3
"""Use original zoning method with offline snapshots and safe generated output."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.land_use_zoning.zoning import main

if __name__=='__main__':
    args=sys.argv[1:]
    # Explicit --allow-download opts into contacting sources whose content may have changed.
    allow='--allow-download' in args
    args=[x for x in args if x!='--allow-download']
    if '--offline' not in args and not allow:args.append('--offline')
    if '--workdir' not in args:args+=['--workdir','outputs/generated/zoning']
    raise SystemExit(main(args))
