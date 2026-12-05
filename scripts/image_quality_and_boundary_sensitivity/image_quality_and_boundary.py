"""Section 3.3.6: orchestrate the image-quality and ROI-boundary checks."""
from pathlib import Path
from scripts.building_footprint_quality.roi_boundary_sensitivity import run_boundary_sensitivity
from scripts.sentinel2_image_quality.quality import build_quality_table, add_frozen_ndvi_counts
from scripts.sentinel2_image_quality.scl_reaggregation import run_scl_reaggregation

def run_image_quality_and_boundary(frozen_root, evidence_dir, output_dir, results=None,
                                   audit_csv=None, raster_dir=None, reaggregate_scl=False):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    frames={'scl_quality':build_quality_table(out/'quality',evidence_dir)}
    from scripts.data import load_local
    from scripts.config import CITY_CONFIG
    if results is not None and all(set(results[city]) == set(cfg["dates"]) for city, cfg in CITY_CONFIG.items()):
        frames["scl_quality"] = add_frozen_ndvi_counts(frames["scl_quality"], lambda city, kind, day: load_local(frozen_root, city, kind, day), CITY_CONFIG, out/"quality")
    frames['boundary_summary'],frames['boundary_contrasts']=run_boundary_sensitivity(frozen_root,out/'boundary',results)
    if reaggregate_scl:
        if audit_csv is None or raster_dir is None: raise ValueError('Exact-scene audit CSV and native SCL rasters are required')
        frames['scl_reaggregation']=run_scl_reaggregation(frozen_root,audit_csv,raster_dir,out/'scl_reaggregation')
    return frames
