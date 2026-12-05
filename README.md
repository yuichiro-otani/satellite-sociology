# Satellite Sociology

Reproducibility materials for:

**Satellite Sociology: Interpreting Spatial Traces of Human Activity from Earth Observation Data**

Author: **Yuichiro Otani**

## Main file

`Satellite_Sociology.ipynb` provides the workflow for reproducing the empirical calculations, robustness checks, land-use zoning comparisons, manuscript figures, and baseline Sentinel-2 True Color images.

The Python implementations used by the notebook are organized by analytical method under `scripts/`.

## Study areas

- Shinagawa, Tokyo, Japan
- Christchurch, New Zealand

## Availability

The complete reproducibility materials, including the Jupyter notebook, Python scripts, frozen analytical datasets, computational tests, and documentation, are archived on Zenodo.

Current release:

https://doi.org/10.5281/zenodo.24874410

Previous release:

https://doi.org/10.5281/zenodo.22144243

The software and documentation are also available on GitHub:

https://github.com/yuichiro-otani/satellite-sociology

The GitHub repository intentionally excludes frozen analytical datasets and generated analytical outputs.

## Getting started

Download the complete reproducibility archive from the current Zenodo release:

`Satellite_Sociology_20261206.zip`

Extract the archive:

~~~bash
unzip Satellite_Sociology_20261206.zip
cd Satellite_Sociology
~~~

The archive contains the software and frozen analytical inputs required to reproduce the empirical analysis. No separate data archive is required.

The main directory structure is:

~~~text
Satellite_Sociology/
├── README.md
├── Satellite_Sociology.ipynb
├── CITATION.cff
├── LICENSE
├── requirements.txt
├── pyproject.toml
├── SHA256SUMS.txt
├── scripts/
├── tests/
├── data/
└── outputs/
~~~

## Analytical inputs

The analytical workflow uses frozen building footprints, NDVI observations, Sentinel-2 imagery, official land-use zoning datasets, and park geometries.

The analytical inputs are organized as follows:

~~~text
data/
├── README.md
├── imagery_quality_inventory_scl_all_dates.csv
├── hagley_botanic_parks.geojson
├── gis01_youtochiiki.zip
├── ccc_dpzone.geojson
├── parquet/
│   ├── shinagawa/
│   │   ├── buildings.parquet.gz
│   │   ├── ndvi_2025-06-17.parquet.gz
│   │   ├── ndvi_2025-07-20.parquet.gz
│   │   ├── ndvi_2025-07-25.parquet.gz
│   │   ├── ndvi_2025-09-08.parquet.gz
│   │   └── ndvi_2025-09-25.parquet.gz
│   └── christchurch/
│       ├── buildings.parquet.gz
│       ├── ndvi_2025-12-08.parquet.gz
│       ├── ndvi_2026-02-01.parquet.gz
│       ├── ndvi_2026-02-21.parquet.gz
│       └── ndvi_2026-03-03.parquet.gz
├── rasters/
└── stac/
~~~

The archive includes eleven GeoParquet files, nine native Sentinel-2 Scene Classification Layer (SCL) rasters, two baseline True Color rasters, official GIS snapshots, scene metadata, and the frozen SCL audit inventory.

See [data/README.md](data/README.md) for data sources, versions, attribution, licensing conditions, and input requirements.

The reproduction workflow does not silently replace missing frozen analytical inputs with newly downloaded data.

## Coordinate reference systems

Area and buffer calculations use:

- Shinagawa: `EPSG:32654`
- Christchurch: `EPSG:32759`

Reprojection to `EPSG:3857` occurs only for contextual basemap display.

## Installation

The validated command-line reproduction environment used Python 3.12.3.

Run the following commands from the repository root:

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
~~~

## Reproduction

### Jupyter Notebook

If JupyterLab is not already installed:

~~~bash
python -m pip install jupyterlab
~~~

Launch the notebook:

~~~bash
jupyter lab Satellite_Sociology.ipynb
~~~

Run all cells in order using a Python kernel with the required dependencies installed.

Notebook execution outputs are intentionally cleared in the distributed notebook.

### Command-line execution

Alternatively, execute the complete analytical workflow from the repository root:

~~~bash
python scripts/reproduce_all.py --scope all
~~~

The workflow generates the empirical calculations, robustness checks, spatial autocorrelation results, land-use zoning comparisons, and figures.

To display the available execution options:

~~~bash
python scripts/reproduce_all.py --help
~~~

## Analysis scripts

The Python implementations are organized by analytical method, including:

- Baseline imagery and indicator calculations
- LBVII component decomposition
- Image-date sensitivity
- Analytical-scale sensitivity
- Indicator-specification sensitivity
- Footprint-inclusion sensitivity
- ROI composition and park sensitivity
- Building footprint quality
- Sentinel-2 image quality and ROI boundary sensitivity
- Global spatial autocorrelation
- Land-use zoning

See [scripts/README.md](scripts/README.md) for the analytical modules and their corresponding implementations.

## CARTO basemap

CARTO Positron is an optional contextual map background. The analytical results do not depend on it.

The reproduction workflow defaults to no basemap. To enable it in the baseline figure call, set `add_basemap=True` and provide a CARTO API key in the environment:

~~~bash
export CARTO_API_KEY="your_key_here"
~~~

No API key is stored in the notebook.

## Sentinel-2 True Color images

True Color PNGs are generated using the exact baseline scene identifiers recorded in the frozen SCL inventory and local visual rasters under `data/rasters/`.

The corresponding STAC metadata are provided under `data/stac/`. The default workflow does not download replacement data.

## Outputs

Running the notebook or command-line workflow generates CSV tables, figures, maps, and other analytical results under:

~~~text
outputs/generated/
~~~

Output files and subdirectories are created during execution.

Generated analytical outputs are intentionally omitted from both the Zenodo archive and the GitHub repository. They can be reproduced using the supplied software and frozen analytical inputs.

## Validation

The complete analytical workflow was successfully executed on Linux (x86_64) on December 5, 2026, using the frozen analytical inputs.

Both the command-line workflow and the Jupyter notebook were successfully executed.

To verify newly generated analytical results against selected numerical values reported in the manuscript:

~~~bash
python scripts/verify_results.py --generated-root outputs/generated
~~~

All six numerical consistency checks passed:

- Baseline building counts and BVEI
- Ring-buffer results
- Global Moran's I
- Seven ROI configurations
- Land-use zoning
- Nine-scene SCL audit inventory

All 15 manuscript tables were also reviewed against the reproduced analytical results at their reported numerical precision.

### Validated command-line environment

| Component | Version |
|---|---|
| Operating system | Linux x86_64 |
| Python | 3.12.3 |
| pandas | 3.1.2 |
| NumPy | 2.5.5 |
| GeoPandas | 1.2.1 |
| Shapely | 2.2.0 |
| SciPy | 1.18.1 |
| Rasterio | 1.5.2 |
| PyArrow | 26.0.1 |

### Computational tests

Computational tests are provided under `tests/`.

~~~bash
python -m pip install pytest
python -m pytest -q
~~~

The standalone computational test suite completed with six tests passed and one optional external archive test skipped.

To audit a compatible, separately archived reference release:

~~~bash
python scripts/verify_results.py --reference-root /path/to/archive
~~~

The optional external archive test is skipped unless `SATELLITE_SOCIOLOGY_REFERENCE_ROOT` points to a compatible extracted reference release.

### File integrity

SHA-256 checksums for the version-controlled software and documentation files are provided in `SHA256SUMS.txt`.

To verify these files on Linux:

~~~bash
sha256sum -c SHA256SUMS.txt
~~~

### Reproducibility scope and limitations

The analytical workflow independently recomputes the building-level indicators from frozen building footprints and NDVI observations, including ring-buffer calculations, robustness checks, spatial autocorrelation, park sensitivity, and land-use zoning comparisons.

The SCL class-count summary uses an external frozen audit inventory; baseline SCL masking and BVEI reaggregation are independently recomputed using the supplied native SCL rasters and frozen NDVI observations.

The original data extraction sequence is not fully reconstructed. Reproduction therefore begins with the archived analytical inputs rather than the original acquisition and extraction procedures.

The validated command-line execution required no network access after installation of the required dependencies and extraction of the frozen analytical inputs.

## Citation

Please cite the manuscript and the corresponding version-specific reproducibility release.

Current reproducibility release:

https://doi.org/10.5281/zenodo.24874410

Previous reproducibility release:

https://doi.org/10.5281/zenodo.22144243

`CITATION.cff` contains software citation metadata.

## License

The code in this repository is released under the MIT License.

Frozen analytical data, Sentinel-2 imagery, official GIS datasets, and third-party basemap content are not relicensed by the MIT License and remain subject to their respective source licenses and terms.

See [data/README.md](data/README.md) for dataset-specific licensing conditions and attribution requirements.

No blanket software or data license supersedes the applicable third-party licenses.