# Frozen Analytical Data

Supporting datasets for:

**Satellite Sociology: Interpreting Spatial Traces of Human Activity from Earth Observation Data**

Author: Yuichiro Otani

## Distribution

The frozen analytical inputs are distributed as part of the complete reproducibility archive on Zenodo, together with the Jupyter notebook, Python scripts, computational tests, and documentation.

Current reproducibility archive:

`Satellite_Sociology_20261206.zip`

Current release:

https://doi.org/10.5281/zenodo.24874410

Previous release:

https://doi.org/10.5281/zenodo.22144243

Software repository:

https://github.com/yuichiro-otani/satellite-sociology

The GitHub repository contains the software and documentation but excludes the frozen analytical datasets and generated analytical outputs.

All frozen analytical inputs required for the reproduction workflow are included under the `data/` directory of the Zenodo archive. No separate data archive is required.

## Data Sources and Licensing

### 1. Building footprints

Provider: Overture Maps Foundation

Release: 2024-08-20.0

Source:

https://docs.overturemaps.org/blog/2024-08-20.0/

Files:

- `parquet/shinagawa/buildings.parquet.gz`
- `parquet/christchurch/buildings.parquet.gz`

The original building data were spatially subsetted and processed for the selected observation windows.

License: Open Data Commons Open Database License (ODbL) v1.0.

The distributed building footprint databases are made available under ODbL v1.0.

Attribution:

© OpenStreetMap contributors, Overture Maps Foundation.

Additional source acknowledgements include Microsoft Global ML Building Footprints, Esri Community Maps contributors, and Google Open Buildings, where applicable.

Original source notices and applicable attribution requirements remain in effect.

License:

https://opendatacommons.org/licenses/odbl/1-0/

Attribution and licensing:

https://docs.overturemaps.org/attribution/

OpenStreetMap copyright:

https://www.openstreetmap.org/copyright

### 2. Sentinel-2 satellite observations

Provider: European Union Copernicus Programme / ESA

Product: Sentinel-2 MSI Level-2A

Data access:

- https://registry.opendata.aws/sentinel-2-l2a-cogs/
- https://earth-search.aws.element84.com/v1

Files:

- `parquet/shinagawa/ndvi_*.parquet.gz`
- `parquet/christchurch/ndvi_*.parquet.gz`
- `rasters/*_SCL.tif`
- `rasters/*_visual.tif`
- `stac/`
- `imagery_quality_inventory_scl_all_dates.csv`

The archive includes spatially extracted and processed NDVI observations, nine native SCL rasters, two baseline visual rasters, associated scene metadata, and the retrospective SCL audit inventory.

The raster assets were obtained using the exact scene identifiers from the Earth Search `sentinel-2-c1-l2a` collection.

Attribution for unmodified Sentinel data:

Copernicus Sentinel data 2025, 2026.

Attribution for processed and derived data:

Contains modified Copernicus Sentinel data 2025, 2026.

The data remain subject to the Legal Notice on the Use of Copernicus Sentinel Data and Service Information.

License:

https://ewds.climate.copernicus.eu/licences/ec-sentinel

Data access and processing services are acknowledged where applicable.

### 3. Tokyo land-use zoning

Provider: Tokyo Metropolitan Government

Dataset: Urban Planning Decision Information GIS Data (都市計画決定情報GISデータ)

Data reference date: March 31, 2025

File: `gis01_youtochiiki.zip`

Dataset catalogue:

https://catalog.data.metro.tokyo.lg.jp/dataset/t000008d0000000028

Source file:

https://www.opendata.metro.tokyo.lg.jp/toshiseibi/gis01_youtochiiki.zip

License: Creative Commons Attribution 4.0 International (CC BY 4.0), subject to any applicable third-party rights and source-specific conditions.

Attribution:

Urban Planning Decision Information GIS Data, Tokyo Metropolitan Government, CC BY 4.0.

The analytical workflow processes these data to create broad analytical zoning categories. These categories are not official statutory zoning classifications.

License:

https://creativecommons.org/licenses/by/4.0/

Provider terms:

https://portal.data.metro.tokyo.lg.jp/terms/

### 4. Christchurch land-use zoning

Provider: Christchurch City Council

Dataset: District Plan Zone (DPZone)

FeatureServer layer: 78

Snapshot retrieved: November 2026

File: `ccc_dpzone.geojson`

Source:

https://gis.ccc.govt.nz/server/rest/services/OpenData/DistrictPlan/FeatureServer/78

License: CC BY 4.0 under the Council's published general geospatial data licensing policy, unless otherwise specified by the source provider.

Attribution:

Christchurch City Council, District Plan Zone (DPZone).

The dataset is a frozen GIS snapshot used for research purposes. It is not a reconstructed historical or legally authoritative zoning map.

The analytical workflow groups source classifications into broad analytical categories.

### 5. Christchurch park boundaries

Provider: Christchurch City Council

Dataset: Park, GreenAsset FeatureServer layer 12

Snapshot retrieved: November 19, 2026

File: `hagley_botanic_parks.geojson`

Source:

https://gis.ccc.govt.nz/server/rest/services/OpenData/GreenAsset/FeatureServer/12

The distributed data contain selected park geometries associated with Hagley Park and the Botanic Gardens.

License: CC BY 4.0 under the Council's published general geospatial data licensing policy, unless otherwise specified by the source provider.

Attribution:

Christchurch City Council, Park dataset.

Council geospatial licensing policy:

https://ccc.govt.nz/environment/land/geospatial-services

CC BY 4.0:

https://creativecommons.org/licenses/by/4.0/

## Reproducibility Scope

The archive preserves the frozen analytical inputs and corresponding software used to reproduce the empirical results reported in the revised manuscript.

The software independently recalculates the building-level indicators, robustness checks, spatial autocorrelation statistics, and zoning comparisons from these frozen inputs.

The nine-scene SCL class-count summary uses a frozen audit inventory. Baseline SCL masking and BVEI reaggregation are independently recalculated from the supplied native SCL rasters and NDVI observations.

The original data extraction sequence is not fully reconstructed. Reproduction therefore begins with the archived analytical inputs rather than the original data acquisition and extraction procedures.

The default reproduction workflow uses local analytical inputs and does not download replacement datasets.

Generated analytical outputs are intentionally omitted from the archive and can be reproduced using the accompanying software.

## Validated Computational Environment

The command-line reproduction environment was validated on December 5, 2026:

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

Both the command-line workflow and Jupyter notebook were successfully executed.

All six numerical verification checks passed.

All 15 manuscript tables were reviewed against the reproduced analytical results at their reported numerical precision.

The standalone computational test suite completed with six tests passed and one optional external archive test skipped.

See the repository's main `README.md` for installation, reproduction, and verification instructions.

## Citation

Please cite the manuscript and the corresponding version-specific reproducibility archive when using these analytical inputs.

Current reproducibility release:

https://doi.org/10.5281/zenodo.24874410

Previous reproducibility release:

https://doi.org/10.5281/zenodo.22144243

Citation of the reproducibility archive does not replace the attribution requirements of the original data providers.

## Rights and Redistribution

This archive contains software and datasets subject to different licenses and source-specific terms.

The MIT License applies to the accompanying software and does not relicense third-party data.

The applicable data licenses and terms are:

- Building footprint databases: ODbL v1.0.
- Sentinel-2 observations and derived data: Copernicus Sentinel Data Legal Notice.
- Tokyo land-use zoning: CC BY 4.0, subject to applicable source-specific conditions.
- Christchurch land-use zoning and park geometries: CC BY 4.0, subject to applicable source-specific conditions.

Each dataset remains subject to its respective original license, attribution requirements, and applicable third-party rights.

No blanket software or data license supersedes these source-specific terms.

No additional restriction is imposed on the rights granted by the respective original data licenses.

The data are provided without additional warranty. Users should consult the original providers for authoritative information and subsequent updates.