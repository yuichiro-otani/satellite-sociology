"""Section 3.3.6 / Appendix A.2: original 50 m interior-sample sensitivity."""
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from scripts.config import CITY_CONFIG, EPSILON
from scripts.data import load_local as _load_local
from scripts.baseline_analysis.indicators import compute_indices

def run_boundary_sensitivity(frozen_root, output_dir, result_gdfs=None):
    def load_local(city, kind, day=None):
        return _load_local(frozen_root, city, kind, day)
    # Manuscript reproducibility check
    # Frozen inputs and original results remain unchanged.

    from pathlib import Path
    from shapely.geometry import box
    import numpy as np
    import pandas as pd
    import geopandas as gpd
    display = print

    RADIUS_M = 50
    RUN_ALL_DATES = False  # True: all 9 acquisition dates
    OUT = Path(output_dir)
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    flags = []

    expected_edge = {
        "shinagawa": 2043,
        "christchurch": 1700,
    }

    for city, cfg in CITY_CONFIG.items():

        south, west, north, east = cfg["bbox"]

        roi = gpd.GeoSeries(
            [box(west, south, east, north)],
            crs="EPSG:4326"
        ).to_crs(cfg["crs"]).iloc[0]

        buildings = load_local(city, "buildings")

        dates = (
            cfg["dates"]
            if RUN_ALL_DATES
            else [cfg["baseline_date"]]
        )

        for day in dates:

            # Reuse prior results when available.
            if (
                result_gdfs is not None
                and city in result_gdfs
                and day in result_gdfs[city]
            ):
                result = result_gdfs[city][day].copy()
            else:
                ndvi = load_local(city, "ndvi", day)
                result = compute_indices(
                    buildings,
                    ndvi,
                    cfg["crs"],
                    buffer_radius=RADIUS_M,
                    epsilon=EPSILON,
                )

            result = result.to_crs(cfg["crs"])

            if len(result) != len(buildings):
                raise RuntimeError(
                    f"{city}: building count mismatch"
                )

            # Same footprint-buffer geometry as the
            # previously completed boundary QC.
            buffers = result.geometry.buffer(RADIUS_M)

            outside_area = buffers.difference(roi).area
            edge = outside_area > 1e-8

            full_n = len(result)
            edge_n = int(edge.sum())
            inside_n = full_n - edge_n

            print(
                city, day,
                f"all={full_n:,}",
                f"interior={inside_n:,}",
                f"boundary={edge_n:,}"
            )

            if day == cfg["baseline_date"]:
                expected = expected_edge[city]
                if edge_n != expected:
                    print(
                        "WARNING: previous boundary QC count",
                        f"was {expected}; inspect ROI and CRS."
                    )

            flags.append(pd.DataFrame({
                "city": city,
                "date": day,
                "building_id": (
                    result["id"].to_numpy()
                    if "id" in result.columns
                    else result.index.to_numpy()
                ),
                "buffer_fully_inside_ROI": (~edge).to_numpy(),
                "buffer_outside_area_m2": outside_area.to_numpy(),
            }))

            for metric in ["BVEI", "LBVII"]:

                def clean_values(mask):
                    return (
                        pd.to_numeric(
                            result.loc[mask, metric],
                            errors="coerce"
                        )
                        .replace([np.inf, -np.inf], np.nan)
                        .dropna()
                    )

                all_values = clean_values(
                    pd.Series(True, index=result.index)
                )
                inside_values = clean_values(~edge)
                edge_values = clean_values(edge)

                rows.append({
                    "city": city,
                    "date": day,
                    "metric": metric,
                    "all_buildings": full_n,
                    "interior_buildings": inside_n,
                    "boundary_buildings": edge_n,
                    "excluded_building_pct": (
                        100 * edge_n / full_n
                    ),
                    "all_valid": len(all_values),
                    "interior_valid": len(inside_values),
                    "boundary_valid": len(edge_values),
                    "all_mean": all_values.mean(),
                    "interior_mean": inside_values.mean(),
                    "boundary_mean": edge_values.mean(),
                    "all_median": all_values.median(),
                    "interior_median": inside_values.median(),
                    "boundary_median": edge_values.median(),
                    "mean_delta_interior_minus_all": (
                        inside_values.mean() - all_values.mean()
                    ),
                    "median_delta_interior_minus_all": (
                        inside_values.median() - all_values.median()
                    ),
                })

    summary = pd.DataFrame(rows)
    building_flags = pd.concat(flags, ignore_index=True)

    summary.to_csv(
        OUT / "50m_boundary_sensitivity.csv",
        index=False
    )

    building_flags.to_csv(
        OUT / "roi_boundary_building_flags.csv",
        index=False
    )

    display(summary)

    # Compare the between-city difference using
    # the baseline acquisitions only.
    contrasts = []

    baseline = summary.loc[
        summary.apply(
            lambda r: r["date"] ==
            CITY_CONFIG[r["city"]]["baseline_date"],
            axis=1
        )
    ]

    for metric in ["BVEI", "LBVII"]:
        d = baseline.set_index(["city", "metric"])

        sh = d.loc[("shinagawa", metric)]
        ch = d.loc[("christchurch", metric)]

        full_difference = (
            ch["all_mean"] - sh["all_mean"]
        )
        interior_difference = (
            ch["interior_mean"] - sh["interior_mean"]
        )

        contrasts.append({
            "metric": metric,
            "contrast": "Christchurch minus Shinagawa",
            "all_buildings_difference": full_difference,
            "interior_only_difference": interior_difference,
            "change_in_city_contrast": (
                interior_difference - full_difference
            ),
        })

    contrast_df = pd.DataFrame(contrasts)

    contrast_df.to_csv(
        OUT / "50m_between_city_contrast.csv",
        index=False
    )

    display(contrast_df)

    print("Saved to:", OUT.resolve())
    return summary, contrasts
