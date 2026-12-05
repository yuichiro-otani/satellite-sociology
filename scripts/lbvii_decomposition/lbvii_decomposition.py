#!/usr/bin/env python3
"""Reproducible LBVII component decomposition for Satellite Sociology, SS-018–SS-022.

Inputs: ring_buffer_shinagawa.csv, ring_buffer_christchurch.csv (building-level)
Outputs: component tables, variance accounting, area-stratified sensitivity, and plots.
No raw Sentinel-2 or Overture downloads are needed. Requires pandas, numpy,
matplotlib (the user already has pandas/numpy in Jupyter).

Usage:
  python lbvii_decomposition.py --input-dir . --output-dir ./lbvii_results
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

INPUTS = {
    "Shinagawa": "ring_buffer_shinagawa.csv",
    "Christchurch": "ring_buffer_christchurch.csv",
}
REQUIRED = {
    "id", "area", "BVEI", "LBVII", "BVEI_ring", "LBVII_ring",
}


def read_components(path: Path, city: str, epsilon: float) -> pd.DataFrame:
    d = pd.read_csv(path)
    missing = REQUIRED - set(d.columns)
    if missing:
        raise ValueError(f"{path}: required columns missing: {sorted(missing)}")
    if d["id"].isna().any() or d["id"].duplicated().any():
        raise ValueError(f"{path}: ID missing or duplicated")
    if (d["area"] <= 0).any() or d[list(REQUIRED - {"id"})].isna().any().any():
        raise ValueError(f"{path}: nonpositive area or missing inputs")
    if not np.isfinite(d[list(REQUIRED - {"id"})].to_numpy()).all():
        raise ValueError(f"{path}: infinite input values")

    d["city"] = city
    d["area_component"] = np.log(d["area"] / 1.0)  # A0 = 1 square metre
    d["exposure_component"] = -np.log(d["BVEI"].clip(lower=0) + epsilon)
    d["exposure_component_ring"] = -np.log(d["BVEI_ring"].clip(lower=0) + epsilon)
    d["LBVII_reconstructed"] = d["area_component"] + d["exposure_component"]
    d["LBVII_ring_reconstructed"] = d["area_component"] + d["exposure_component_ring"]
    d["reconstruction_error"] = d["LBVII_reconstructed"] - d["LBVII"]
    d["ring_reconstruction_error"] = d["LBVII_ring_reconstructed"] - d["LBVII_ring"]
    d["exposure_component_delta"] = d["exposure_component_ring"] - d["exposure_component"]
    d["LBVII_ring_delta"] = d["LBVII_ring"] - d["LBVII"]
    d["abs_LBVII_ring_delta"] = d["LBVII_ring_delta"].abs()
    d["area_percentile"] = d["area"].rank(pct=True, method="average")
    d["size_quintile"] = pd.qcut(d["area"].rank(method="first"), 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
    return d


def get_variance_row(d: pd.DataFrame, specification: str) -> dict:
    x = d["area_component"]
    y = d["exposure_component" if specification == "original" else "exposure_component_ring"]
    l = x + y
    var_x, var_y = x.var(ddof=1), y.var(ddof=1)
    cov_xy, var_l = x.cov(y), l.var(ddof=1)
    var_cov = 2 * cov_xy
    # Equal covariance allocation is one transparent attribution convention.
    # It is not a unique share or a causal effect.
    return dict(
        city=d["city"].iloc[0], specification=specification,
        N=len(d), var_area=var_x, var_exposure=var_y,
        covariance_xy=cov_xy, twice_covariance=var_cov,
        var_total=var_l, variance_identity_error=var_l - var_x - var_y - var_cov,
        pure_area_share=var_x / var_l,
        pure_exposure_share=var_y / var_l,
        covariance_share=var_cov / var_l,
        covariance_allocated_area_share=(var_x + cov_xy) / var_l,
        covariance_allocated_exposure_share=(var_y + cov_xy) / var_l,
        spearman_area_exposure=x.corr(y, method="spearman"),
        pearson_area_exposure=x.corr(y),
    )


def summarize_city(d: pd.DataFrame) -> dict:
    delta = d["LBVII_ring_delta"]
    return dict(
        city=d["city"].iloc[0], N=len(d),
        area_component_mean=d["area_component"].mean(),
        exposure_component_mean=d["exposure_component"].mean(),
        LBVII_original_mean=d["LBVII"].mean(),
        LBVII_ring_mean=d["LBVII_ring"].mean(),
        exposure_component_ring_mean=d["exposure_component_ring"].mean(),
        max_reconstruction_abs_error=d["reconstruction_error"].abs().max(),
        max_ring_reconstruction_abs_error=d["ring_reconstruction_error"].abs().max(),
        mean_delta_LBVII=delta.mean(), median_delta_LBVII=delta.median(),
        mean_abs_delta_LBVII=delta.abs().mean(),
        q95_abs_delta_LBVII=delta.abs().quantile(0.95),
        q99_abs_delta_LBVII=delta.abs().quantile(0.99),
        max_abs_delta_LBVII=delta.abs().max(),
        count_abs_delta_over_0_1=int((delta.abs()>0.1).sum()),
        count_abs_delta_over_0_5=int((delta.abs()>0.5).sum()),
        count_BVEI_nonpositive=int((d["BVEI"] <= 0).sum()),
        count_ring_BVEI_nonpositive=int((d["BVEI_ring"] <= 0).sum()),
        spearman_LBVII=d["LBVII"].corr(d["LBVII_ring"], method="spearman"),
        pearson_LBVII=d["LBVII"].corr(d["LBVII_ring"]),
        spearman_area_abs_delta=d["area"].corr(d["abs_LBVII_ring_delta"], method="spearman"),
    )


def plot_distributions(d: pd.DataFrame, city: str, dest: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    # Density to compare variables on the same plot (their scales differ).
    for column, label in [
        ("area_component", "Area component: log(A/A0)"),
        ("exposure_component", "Exposure component: -log(V+epsilon)"),
        ("LBVII", "LBVII (sum)"),
    ]:
        ax.hist(d[column], bins=75, density=True, alpha=0.40, label=label)
    ax.set_xlabel("Log component value")
    ax.set_ylabel("Density")
    ax.set_title(f"{city}: LBVII decomposition (original buffer)")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(dest / f"lbvii_components_{city.lower()}.png", dpi=180)
    plt.close(fig)


def plot_variance(row: dict, city: str, dest: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    labels = ["Area variance", "Exposure variance", "2 × covariance"]
    values = [row["var_area"], row["var_exposure"], row["twice_covariance"]]
    bars = ax.bar(labels, values)
    ax.axhline(0, linewidth=1)
    for bar, val in zip(bars, values):
        ax.annotate(f"{val:+.3f}",
                    (bar.get_x() + bar.get_width()/2, val),
                    xytext=(0, 5 if val >= 0 else -15),
                    textcoords="offset points", ha="center", fontsize=9)
    ax.set_ylabel("Contribution to sample Var(LBVII)")
    ax.set_title(f"{city}: variance identity (original buffer)")
    fig.tight_layout()
    fig.savefig(dest / f"lbvii_variance_{city.lower()}.png", dpi=180)
    plt.close(fig)


def plot_ring_delta(d: pd.DataFrame, city: str, dest: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    delta = d["LBVII_ring_delta"]
    ax.hist(delta.clip(-0.2,0.2), bins=100)
    ax.axvline(0, linewidth=1, linestyle="--")
    ax.set_yscale("log")
    ax.set_xlabel("LBVII ring − LBVII original (clipped to ±0.2 for display)")
    ax.set_ylabel("Number of buildings, log scale")
    ax.set_title(f"{city}: ring-buffer sensitivity of LBVII")
    ax.text(0.03, 0.97, f"n outside ±0.2: {(delta.abs()>0.2).sum():,}",
            transform=ax.transAxes, va="top")
    fig.tight_layout()
    fig.savefig(dest / f"lbvii_ring_delta_{city.lower()}.png", dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path("outputs/generated/ring"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/generated/lbvii_components"))
    parser.add_argument("--epsilon", type=float, default=0.001)
    args = parser.parse_args()
    if args.epsilon <= 0:
        parser.error("epsilon must be positive")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    original = []
    ring = []
    area_groups = []
    city_tables = []
    all_data = []

    for city, name in INPUTS.items():
        d = read_components(args.input_dir / name, city, args.epsilon)
        all_data.append(d)
        var_orig = get_variance_row(d,"original")
        original.append(var_orig)
        ring.append(get_variance_row(d,"ring"))
        city_tables.append(summarize_city(d))
        grp = d.groupby("size_quintile", observed=True).agg(
            N=("id","size"),
            median_area_m2=("area","median"),
            mean_LBVII_delta=("LBVII_ring_delta","mean"),
            median_LBVII_delta=("LBVII_ring_delta","median"),
            mean_abs_LBVII_delta=("abs_LBVII_ring_delta","mean"),
        ).reset_index()
        grp.insert(0,"city",city)
        area_groups.append(grp)
        plot_distributions(d,city,args.output_dir)
        plot_variance(var_orig,city,args.output_dir)
        plot_ring_delta(d,city,args.output_dir)

    full = pd.concat(all_data,ignore_index=True)
    assert len(full) == 95611, "Different baseline from the provided manuscript building sample"
    assert full[["city","id"]].duplicated().sum() == 0
    assert full["reconstruction_error"].abs().max() < 1e-9
    assert full["ring_reconstruction_error"].abs().max() < 1e-9
    assert full["exposure_component_delta"].sub(full["LBVII_ring_delta"]).abs().max() < 1e-9

    cols_base = ["city","id","area","BVEI","area_component","exposure_component","LBVII_reconstructed","LBVII","reconstruction_error"]
    full[cols_base].to_csv(args.output_dir/"lbvii_decomposition.csv",index=False)
    cols_ring = ["city","id","area","BVEI","BVEI_ring","area_component","exposure_component","exposure_component_ring","LBVII","LBVII_ring","LBVII_ring_delta","abs_LBVII_ring_delta","exposure_component_delta","area_percentile","size_quintile"]
    full[cols_ring].to_csv(args.output_dir/"lbvii_ring_comparison.csv",index=False)
    pd.DataFrame(original+ring).to_csv(args.output_dir/"lbvii_variance_decomposition.csv",index=False)
    pd.DataFrame(city_tables).to_csv(args.output_dir/"lbvii_city_summary.csv",index=False)
    pd.concat(area_groups,ignore_index=True).to_csv(args.output_dir/"lbvii_area_quintile_comparison.csv",index=False)

    print("BUILDING COUNTS:", {city: len(d) for city,d in zip(INPUTS,all_data)})
    print("CITY SUMMARY:")
    print(pd.DataFrame(city_tables).to_string(index=False))
    print("VARIANCE DECOMPOSITION:")
    print(pd.DataFrame(original+ring).to_string(index=False))
    print("Wrote:", args.output_dir.resolve())

if __name__ == "__main__":
    main()
