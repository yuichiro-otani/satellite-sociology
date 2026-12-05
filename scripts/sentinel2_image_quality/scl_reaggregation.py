"""Section 3.3.6 / Appendix B: reaggregate frozen NDVI after native SCL exclusions."""
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from scripts.config import CITY_CONFIG, EPSILON
from scripts.data import load_local as _load_local
from scripts.baseline_analysis.indicators import compute_indices

def run_scl_reaggregation(frozen_root, audit_csv, raster_dir, output_dir, allow_download=False):
    TABLE_DIR = Path(output_dir); TABLE_DIR.mkdir(parents=True,exist_ok=True)
    def load_local(city, kind, day=None):
        return _load_local(frozen_root, city, kind, day)
    import numpy as np
    import pandas as pd
    import requests
    import rasterio
    from rasterio.windows import Window
    from rasterio.transform import rowcol
    display = print

    # Manuscript reproducibility check
    EXCLUDED_SCL = {0, 1, 3, 7, 8, 9, 10, 11}
    TEST_RADII = [50, 100]

    audit = pd.read_csv(
        audit_csv
    )

    summary_rows = []
    building_rows = []

    for city, cfg in CITY_CONFIG.items():
        day = cfg["baseline_date"]

        # Identify the exact scene used by the audit
        match = audit.loc[
            (audit["city"] == city)
            & (audit["date"] == day)
            & (audit["region"] == "ROI")
        ]

        if len(match) != 1:
            raise ValueError(
                f"Expected one baseline scene: {city}, {day}"
            )

        scene_id = match.iloc[0]["scene_id"]

        # Require frozen native SCL raster, or explicitly opt in to public STAC.
        local = Path(raster_dir) / f"{scene_id}_SCL.tif"
        if local.is_file():
            raster_path = str(local)
        elif allow_download:
            response = requests.get("https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/" + scene_id, timeout=(10,45))
            response.raise_for_status()
            item = response.json()
            if item["id"] != scene_id:
                raise RuntimeError("STAC scene ID mismatch")
            raster_path = item["assets"]["scl"]["href"]
        else:
            raise FileNotFoundError(f"Supply {local}, or explicitly enable exact-scene STAC access")

        # Read frozen analytical inputs
        buildings = load_local(city, "buildings")
        ndvi = load_local(city, "ndvi", day)

        if ndvi.crs is None:
            ndvi = ndvi.set_crs("EPSG:4326")

        if not ndvi.geometry.geom_type.eq("Point").all():
            raise ValueError("NDVI geometries must be points")

        # Assign native SCL values to each frozen NDVI point
        with rasterio.open(raster_path) as src:
            points = ndvi.to_crs(src.crs)

            rr, cc = rowcol(
                src.transform,
                points.geometry.x.to_numpy(),
                points.geometry.y.to_numpy()
            )
            rr = np.asarray(rr, dtype=np.int64)
            cc = np.asarray(cc, dtype=np.int64)

            inside = (
                (rr >= 0) & (rr < src.height)
                & (cc >= 0) & (cc < src.width)
            )
            if not inside.all():
                raise RuntimeError(
                    f"{city}: {sum(~inside)} NDVI points "
                    "outside the SCL raster"
                )

            r0, r1 = int(rr.min()), int(rr.max()) + 1
            c0, c1 = int(cc.min()), int(cc.max()) + 1

            scl_array = src.read(
                1,
                window=Window(c0, r0, c1-c0, r1-r0),
                masked=False
            )

            scl_codes = scl_array[rr-r0, cc-c0]

        excluded = np.isin(
            scl_codes, list(EXCLUDED_SCL)
        )

        ndvi_clean = ndvi.loc[~excluded].copy()

        print(
            f"\n{city} {day}: "
            f"NDVI points={len(ndvi):,}, "
            f"SCL-excluded={excluded.sum():,}"
        )

        for radius in TEST_RADII:
            original = compute_indices(
                buildings, ndvi, cfg["crs"],
                buffer_radius=radius, epsilon=EPSILON
            )
            corrected = compute_indices(
                buildings, ndvi_clean, cfg["crs"],
                buffer_radius=radius, epsilon=EPSILON
            )

            before = original["BVEI"].to_numpy()
            after = corrected["BVEI"].to_numpy()
            delta = after - before

            changed = (
                ~np.isclose(
                    before, after,
                    atol=1e-12, rtol=0,
                    equal_nan=True
                )
            )

            # Count buildings intersecting excluded NDVI points
            b_proj = buildings.to_crs(cfg["crs"]).copy()
            buffers = b_proj[["geometry"]].copy()
            buffers.geometry = buffers.geometry.buffer(radius)

            bad_points = ndvi.loc[
                excluded, ["geometry"]
            ].to_crs(cfg["crs"])

            if len(bad_points):
                hits = gpd.sjoin(
                    buffers,
                    bad_points,
                    how="inner",
                    predicate="intersects"
                )
                buildings_exposed = hits.index.nunique()
            else:
                buildings_exposed = 0

            summary_rows.append({
                "city": city,
                "date": day,
                "buffer_m": radius,
                "scene_id": scene_id,
                "ndvi_points": len(ndvi),
                "excluded_ndvi_points": int(excluded.sum()),
                "buildings": len(buildings),
                "buildings_exposed": buildings_exposed,
                "buildings_BVEI_changed": int(changed.sum()),
                "mean_abs_BVEI_change": float(
                    np.nanmean(np.abs(delta))
                ),
                "max_abs_BVEI_change": float(
                    np.nanmax(np.abs(delta))
                ),
                "BVEI_spearman": original["BVEI"].corr(
                    corrected["BVEI"], method="spearman"
                ),
            })

            for ix in np.flatnonzero(changed):
                building_rows.append({
                    "city": city,
                    "date": day,
                    "buffer_m": radius,
                    "building_row": int(ix),
                    "BVEI_original": before[ix],
                    "BVEI_masked": after[ix],
                    "BVEI_delta": delta[ix],
                    "LBVII_original": original["LBVII"].iloc[ix],
                    "LBVII_masked": corrected["LBVII"].iloc[ix],
                })

    impact_summary = pd.DataFrame(summary_rows)
    impact_buildings = pd.DataFrame(building_rows)

    display(impact_summary)

    impact_summary.to_csv(
        TABLE_DIR / "scl_impact_summary.csv",
        index=False
    )
    impact_buildings.to_csv(
        TABLE_DIR / "scl_affected_buildings.csv",
        index=False
    )
    return impact_summary
