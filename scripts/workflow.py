"""Offline reproduction from frozen inputs; all derived files are generated locally."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .config import CITY_CONFIG,BUFFER_RADIUS_M,EPSILON
from .data import validate_local_cache,load_local
from scripts.baseline_analysis.indicators import compute_indices
from scripts.footprint_inclusion_sensitivity.ring import compute_ring_indices,pair_ring_baseline,ring_summary
from scripts.roi_composition_and_park_sensitivity.robustness import run_roi_analysis
from scripts.spatial_autocorrelation.spatial import run_moran
from scripts.sentinel2_image_quality.quality import build_quality_table,add_frozen_ndvi_counts
from scripts.building_footprint_quality.spatial_resolution import small_footprint_diagnostic


def prepare_baseline(frozen_root, scope="baseline", config=CITY_CONFIG,
                     output_dir=None, validate_counts=True):
    """Return original date-indexed GeoDataFrames; preserve baseline indicator rules."""
    validate_local_cache(frozen_root, dates="all" if scope=="all" else "baseline",city_config=config)
    results={};rows=[]
    for city,cfg in config.items():
        builds=load_local(frozen_root,city,"buildings")
        if validate_counts and city in ("shinagawa","christchurch"):
            n={"shinagawa":67402,"christchurch":28209}[city]
            if len(builds)!=n:raise AssertionError(f"{city}: expected {n} buildings, got {len(builds)}")
        days=cfg["dates"] if scope=="all" else (cfg["baseline_date"],)
        results[city]={}
        for date in days:
            ndvi=load_local(frozen_root,city,"ndvi",date)
            analyzed=compute_indices(builds,ndvi,cfg["crs"],BUFFER_RADIUS_M,EPSILON)
            results[city][date]=analyzed
            rows.append({"city":city,"date":date,"N_buildings":len(analyzed),
                         "BVEI_mean":float(analyzed.BVEI.mean()),
                         "LBVII_mean":float(analyzed.LBVII.mean()),
                         "BVEI_missing":int(analyzed.BVEI.isna().sum())})
    summary=pd.DataFrame(rows)
    if output_dir is not None:
        output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
        summary.to_csv(output/"baseline_summary.csv",index=False)
    return results,summary


def recompute_rings(result_gdfs,frozen_root,city_config,output_dir):
    """Independent NDVI point reaggregation using the original strict ring containment predicate."""
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for city,cfg in city_config.items():
        day=cfg["baseline_date"]
        builds=load_local(frozen_root,city,"buildings")
        ndvi=load_local(frozen_root,city,"ndvi",day)
        ring=compute_ring_indices(builds,ndvi,cfg["crs"],BUFFER_RADIUS_M,EPSILON)
        pair=pair_ring_baseline(result_gdfs[city][day],ring)
        pair.to_csv(out/f"ring_buffer_{city}.csv",index=False)
        rows.append(ring_summary(pair,city))
    summary=pd.DataFrame(rows)
    summary.to_csv(out/"ring_buffer_summary.csv",index=False)
    return summary


def required_input(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Missing frozen input: {path}")
    return path


def run_zoning(frozen, evidence, ring_dir, out):
    from scripts.land_use_zoning.zoning import main
    from scripts.land_use_zoning.zoning_tables import validate_and_summarize
    out = Path(out)
    main(["--offline", "--workdir", str(out), "--frozen-root", str(frozen),
          "--bvei-dir", str(ring_dir), "--tokyo-zip", str(required_input(evidence/"gis01_youtochiiki.zip")),
          "--ccc-geojson", str(required_input(evidence/"ccc_dpzone.geojson"))])
    summary, vintage = validate_and_summarize(out/"results")
    summary.to_csv(out/"table10_reproduced.csv", index=False)
    vintage.to_csv(out/"christchurch_vintage_reproduced.csv", index=False)
    return summary, vintage


def run_reproduction(project_root=".", frozen_root=None, evidence_dir=None, output_dir=None,
                     scope="all", permutations=999, include_roi=True, include_quality=True,
                     include_moran=True, include_figures=True, include_zoning=True,
                     include_native_rasters=True):
    root=Path(project_root).resolve()
    frozen=Path(frozen_root).resolve() if frozen_root else root/"data/parquet"
    evidence=Path(evidence_dir).resolve() if evidence_dir else root/"data"
    out=Path(output_dir).resolve() if output_dir else root/"outputs/generated"
    out.mkdir(parents=True,exist_ok=True)
    park_file=required_input(evidence/"hagley_botanic_parks.geojson") if include_roi else None
    audit=required_input(evidence/"imagery_quality_inventory_scl_all_dates.csv") if include_quality or (include_figures and include_native_rasters) else None
    if include_zoning:
        required_input(evidence/"gis01_youtochiiki.zip")
        required_input(evidence/"ccc_dpzone.geojson")
    if include_native_rasters and audit is not None:
        table=pd.read_csv(audit)
        for city,cfg in CITY_CONFIG.items():
            scene=table.loc[(table.city==city)&(table.date==cfg["baseline_date"])&(table.region=="ROI"),"scene_id"]
            if len(scene)!=1: raise ValueError(f"Expected one baseline scene for {city}")
            for kind in (["SCL"] if include_quality else [])+(["visual"] if include_figures else []):
                required_input(root/"data/rasters"/f"{scene.iloc[0]}_{kind}.tif")
    result, baseline=prepare_baseline(frozen,scope,CITY_CONFIG,out/"baseline")
    artifacts={"baseline":baseline}
    from scripts.baseline_analysis.statistics import baseline_summary_statistics, baseline_sanity, describe_all_dates
    artifacts["table1"]=baseline_summary_statistics(result,CITY_CONFIG,out/"baseline")
    baseline_sanity(result,CITY_CONFIG,out/"baseline")
    describe_all_dates(result,out/"baseline")
    ring_dir=out/"ring"
    artifacts["ring"]=recompute_rings(result,frozen,CITY_CONFIG,ring_dir)
    from scripts.additional_robustness_checks.ring_and_lbvii_tables import build_ring_and_component_tables
    artifacts["components"]=build_ring_and_component_tables(ring_dir,out/"lbvii_components")
    if scope=="all":
        from .sensitivity import run_notebook_sensitivities
        artifacts["core_sensitivity"]=run_notebook_sensitivities(result,frozen,CITY_CONFIG,out/"sensitivity")
    if include_roi:
        artifacts["roi"]=run_roi_analysis(result,CITY_CONFIG,out/"roi",park_geojson=park_file)
    if include_quality:
        from scripts.image_quality_and_boundary_sensitivity.image_quality_and_boundary import run_image_quality_and_boundary
        artifacts["quality"]=run_image_quality_and_boundary(frozen,evidence,out/"image_quality_and_boundary",result,audit_csv=audit,raster_dir=root/"data/rasters",reaggregate_scl=include_native_rasters)
        artifacts["small_footprints"]=small_footprint_diagnostic(result,CITY_CONFIG,out/"quality")
        if frozen != root/"data/parquet":
            raise ValueError("Footprint audit requires frozen inputs staged under project data/parquet")
        from scripts.building_footprint_quality.footprint_and_park_quality import building_qc,boundary_qc,parks_impact
        audit_dir=out/"footprint_and_park_quality"; audit_dir.mkdir(parents=True,exist_ok=True)
        cached,artifacts["footprint_quality"]=building_qc(root,audit_dir)
        artifacts["footprint_boundary_quality"]=boundary_qc(root,audit_dir,cached)
        if include_roi:
            artifacts["park_quality"]=parks_impact(root,audit_dir,cached,str(park_file))
    if include_moran:
        artifacts["moran"]=run_moran(result,CITY_CONFIG,out/"moran",permutations=permutations,evidence_dir=ring_dir,k=8,seed=20261120)
    if include_zoning:
        artifacts["zoning"]=run_zoning(frozen,evidence,ring_dir,out/"zoning")
    if include_figures:
        from scripts.baseline_analysis.figures import plot_baseline_figures
        plot_baseline_figures(result,out/"baseline_figures",add_basemap=False)
        if include_roi:
            from scripts.roi_composition_and_park_sensitivity.roi_figures import plot_roi_figures
            from scripts.roi_composition_and_park_sensitivity.contrast_figures import plot_roi_contrast_dotplot
            plot_roi_figures(result,CITY_CONFIG,artifacts["roi"],out/"roi")
            plot_roi_contrast_dotplot(out/"roi/roi_contrasts.csv",out/"roi/roi_sensitivity_figures")
        if include_moran:
            from scripts.spatial_autocorrelation.moran_figures import plot_moran_figures
            plot_moran_figures(artifacts["moran"],out/"moran")
        if include_native_rasters:
            from scripts.baseline_imagery.true_color import plot_true_color
            plot_true_color(audit,root/"data/rasters",out/"true_color")
    manifest={"scope":scope,"ring_mode":"recomputed","permutations":permutations,
              "scl_counts":"external frozen inventory; not independently recounted" if include_quality else "skipped",
              "native_rasters":include_native_rasters,"components":list(artifacts),"network_access_used":False}
    (out/"run_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    return artifacts
