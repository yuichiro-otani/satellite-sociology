#!/usr/bin/env python3
"""CLI for existing Table 10 postprocessing, preserving original assertions."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.land_use_zoning.zoning_tables import main
if __name__=="__main__": raise SystemExit(main())
