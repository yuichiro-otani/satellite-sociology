# Analysis scripts

Scripts are organized according to the December 4, 2026 manuscript. All active Python implementations reside in `scripts/`; the common configuration and frozen-data loaders are shared to avoid inconsistent specifications.

## Manuscript-to-script index

The paths below are relative to `scripts/`.

| Manuscript | Directory | Main implementation | Output |
| --- | --- | --- | --- |
| §2.3 | [`baseline_imagery/`](baseline_imagery/) | `true_color.py` | Figure 2 |
| §§3.1–3.2 | [`baseline_analysis/`](baseline_analysis/) | `indicators.py`, `statistics.py`, `figures.py` | Table 1; Figures 3–6 |
| §3.2.3 | [`lbvii_decomposition/`](lbvii_decomposition/) | `lbvii_decomposition.py` | Table 2 |
| §3.3.1 | [`image_date_sensitivity/`](image_date_sensitivity/) | `date_sensitivity.py` | Table 3 |
| §3.3.2 | [`analytical_scale_sensitivity/`](analytical_scale_sensitivity/) | `scale_sensitivity.py` | Tables 4–5 |
| §3.3.3 | [`indicator_specification_sensitivity/`](indicator_specification_sensitivity/) | `indicator_sensitivity.py` | Tables 6–7 |
| §3.3.4 / C.1 | [`footprint_inclusion_sensitivity/`](footprint_inclusion_sensitivity/) | `ring.py` | Table 8; ring pixel reaggregation |
| §3.3.5 / C.2 | [`roi_composition_and_park_sensitivity/`](roi_composition_and_park_sensitivity/) | `robustness.py`, `contrast_figures.py` | Figure 7; Tables 14–15 |
| §3.3.6 | [`image_quality_and_boundary_sensitivity/`](image_quality_and_boundary_sensitivity/) | `image_quality_and_boundary.py` | SCL and boundary diagnostics; uses Appendix A/B modules |
| §3.3.7 | [`spatial_autocorrelation/`](spatial_autocorrelation/) | `spatial.py` | Table 9 |
| §3.4 / C.3 | [`land_use_zoning/`](land_use_zoning/) | `zoning.py`, `zoning_tables.py` | Table 10 and vintage sensitivity |
| Appendix A | [`building_footprint_quality/`](building_footprint_quality/) | `footprint_and_park_quality.py`, `roi_boundary_sensitivity.py`, `spatial_resolution.py` | Table 11 and footprint-size diagnostic |
| Appendix B | [`sentinel2_image_quality/`](sentinel2_image_quality/) | `quality.py`, `scl_reaggregation.py` | Table 12 and masked-NDVI sensitivity |
| Appendix C | [`additional_robustness_checks/`](additional_robustness_checks/) | `ring_and_lbvii_tables.py`; ROI and zoning modules above | Table 13; C.1–C.3 |

Shared modules: `config.py` (city/date/CRS parameters), `data.py` (frozen observations), `workflow.py` (orchestration), `sensitivity.py` (sensitivity orchestration), and `validation.py` (archived reference tolerances).

## Reproduction

Run from the repository root after staging the inputs described in [data/README.md](../data/README.md).

```bash
python scripts/reproduce_all.py
```

The notebook provides the individual executable analysis steps. Ring measurements are calculated before decomposition, Moran's I and zoning. Park intersections are calculated from the frozen park geometry. The zoning overlay runs offline from the original GIS snapshots. All generated results go to `outputs/generated/`.

The SCL count table is reconstructed from an external frozen audit inventory; the native baseline SCL reaggregation is a separate calculation. `--skip-native-rasters` omits the raster-dependent checks. Use `--help` for other partial-run options.

Optional external archive audit:

```bash
python scripts/verify_results.py --reference-root /path/to/extracted/reference-release
```

This checks archived values, not new computations. The archive must retain the paths expected by the audit script.
