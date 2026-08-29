# Satellite Sociology

Reproducibility materials for:

**Satellite Sociology: Interpreting Spatial Traces of Human Activity from Earth Observation Data**

Author: **Yuichiro Otani**

## Main file

`Satellite_Sociology.ipynb` reproduces the empirical calculations, robustness checks, manuscript figures, and baseline Sentinel-2 True Color images.

## Study areas

- Shinagawa, Tokyo, Japan
- Christchurch, New Zealand

## Analytical inputs

The numerical workflow uses frozen GeoParquet inputs. The expected structure is:

```text
data/parquet/
├── shinagawa/
│   ├── buildings.parquet.gz
│   ├── ndvi_2025-06-17.parquet.gz
│   ├── ndvi_2025-07-20.parquet.gz
│   ├── ndvi_2025-07-25.parquet.gz
│   ├── ndvi_2025-09-08.parquet.gz
│   └── ndvi_2025-09-25.parquet.gz
└── christchurch/
    ├── buildings.parquet.gz
    ├── ndvi_2025-12-08.parquet.gz
    ├── ndvi_2026-02-01.parquet.gz
    ├── ndvi_2026-02-21.parquet.gz
    └── ndvi_2026-03-03.parquet.gz
```

The notebook does not silently replace missing frozen analytical inputs with newly downloaded data.

A frozen archival version of the reproducibility materials is available on Zenodo:

https://doi.org/10.5281/zenodo.22144243


## Coordinate reference systems

Area and buffer calculations use:

- Shinagawa: `EPSG:32654`
- Christchurch: `EPSG:32759`

Reprojection to `EPSG:3857` occurs only for contextual basemap display.

## Installation

The validated run used Python 3.12.3.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Then open `Satellite_Sociology.ipynb`.

## CARTO basemap

CARTO Positron is used only as a contextual map background. The analytical results do not depend on it.

To include the manuscript basemap, set a CARTO API key outside the notebook:

```bash
export CARTO_API_KEY="your_key_here"
```

No API key is stored in the public notebook. Without the key, analytical maps are still generated without the contextual basemap.

## Sentinel-2 True Color images

STAC metadata are cached under `data/stac/`. True Color PNG generation uses the Sentinel-2 visual asset referenced by the cached STAC item. Network access is required if the remote visual asset is not locally available.

## Outputs

The Zenodo archive includes the validated generated outputs under:

```text
outputs/
├── figures/
└── tables/
```

The GitHub package is intentionally lighter and omits frozen analytical data and generated output files.

## Validation

The supplied execution was checked before packaging:

- no notebook error outputs were present;
- baseline BVEI had zero missing building values in both study areas;
- the baseline and robustness tables were generated successfully;
- the manuscript maps, histograms, LBVII scatter plots, robustness figures, and True Color PNG files were present.

See `VALIDATION.md` in the Zenodo package for the recorded validation summary.

## Citation

Please cite the archived reproducibility materials using the Zenodo DOI:

https://doi.org/10.5281/zenodo.22144243

`CITATION.cff` is also included for citation metadata.

## License

The code in this repository is released under the MIT License.

Frozen analytical data, Sentinel-2 imagery, and third-party basemap content are not relicensed by the MIT License and remain subject to their respective source licenses and terms.
