"""Figures 3–6: original histogram, footprint/BVEI scatter and building maps.
Basemaps require an explicit CARTO key and live access; disabled by default.
"""
from pathlib import Path
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.ticker import FuncFormatter
import seaborn as sns
from scripts.config import CITY_CONFIG

def plot_baseline_figures(result_gdfs, output_dir, add_basemap=False):
    import contextily as cx
    FIGURE_DIR = Path(output_dir)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    CARTO_API_KEY = os.environ.get('CARTO_API_KEY')
    sns.set_style("whitegrid")
    plt.rcParams["font.family"] = "DejaVu Sans"
    def save_paper_figure(fig, stem, dpi=300):
        png = FIGURE_DIR / f"{stem}.png"
        pdf = FIGURE_DIR / f"{stem}.pdf"
        fig.savefig(png, dpi=dpi, bbox_inches="tight")
        fig.savefig(pdf, bbox_inches="tight")
        print("Saved:", png)
        print("Saved:", pdf)
    def save_figure(fig, stem, dpi=300):
        """Save supplementary robustness figures."""
        save_paper_figure(fig, stem, dpi=dpi)
    def plot_map(gdf, column, stem, cmap="RdYlGn",
                 cmap_reverse=False, cvmin=None, cvmax=None,
                 add_basemap=True):
        if gdf.crs is None:
            raise ValueError("gdf.crs is None.")
        g = gdf.to_crs("EPSG:3857").copy()
        if g.empty:
            raise ValueError("The GeoDataFrame is empty.")
        xmin, ymin, xmax, ymax = g.total_bounds
        cmap_obj = mpl.colormaps.get_cmap(cmap)
        if cmap_reverse:
            cmap_obj = cmap_obj.reversed()
        finite = g[column].replace([np.inf, -np.inf], np.nan).dropna()
        vmin = finite.min() if cvmin is None else cvmin
        vmax = finite.max() if cvmax is None else cvmax
        norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)
        fig, ax = plt.subplots(figsize=(6, 6))
        g.plot(
            ax=ax,
            column=column,
            cmap=cmap_obj,
            norm=norm,
            linewidth=0,
            alpha=0.9
        )
        if add_basemap:
            if CARTO_API_KEY:
                tile_url = (
                    "https://basemaps.cartocdn.com/"
                    "rastertiles/light_all/{z}/{x}/{y}.png"
                    f"?key={CARTO_API_KEY}"
                )
            else:
                raise RuntimeError(
                    "CARTO_API_KEY is required to reproduce the "
                    "CARTO Positron basemap."
                )
            cx.add_basemap(
                ax,
                source=tile_url,
                crs=g.crs,
                reset_extent=False,
                attribution=False,
            )
            # Keep attribution on a single line in the exported figure.
            ax.text(
                0.005,
                0.005,
                "© OpenStreetMap contributors © CARTO",
                transform=ax.transAxes,
                fontsize=6,
                ha="left",
                va="bottom",
                zorder=1000,
            )
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect("equal", adjustable="box")
        sm = mpl.cm.ScalarMappable(cmap=cmap_obj, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
        cbar.set_label(f"{column} score")
        ax.margins(0)
        ax.set_axis_off()
        fig.tight_layout()
        save_paper_figure(fig, stem)
        plt.close(fig)
    def plot_paper_figures(city, add_basemap=True):
        cfg = CITY_CONFIG[city]
        gdf = result_gdfs[city][cfg["baseline_date"]]
        required = ["BVEI", "LBVII", "area", "geometry"]
        missing = [c for c in required if c not in gdf.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
        prefix = f"{city}."
        # Figure 1: BVEI histogram
        fig1, ax1 = plt.subplots(figsize=(6, 4))
        sns.histplot(
            gdf["BVEI"].dropna(),
            bins=30,
            kde=True,
            color="forestgreen",
            ax=ax1
        )
        ax1.set_xlabel("BVEI Score")
        ax1.set_ylabel("Frequency")
        fig1.tight_layout()
        save_paper_figure(fig1, f"{prefix}fig_bvei_histogram")
        plt.close(fig1)
        # Figure 2: BVEI map
        plot_map(
            gdf, "BVEI",
            stem=f"{prefix}fig_bvei_map",
            cmap="RdYlGn",
            cmap_reverse=False,
            cvmin=-0.05,
            cvmax=0.6,
            add_basemap=add_basemap
        )
        # Figure 3: LBVII scatter
        fig3, ax3 = plt.subplots(figsize=(6, 4))
        sc = ax3.scatter(
            x=gdf["BVEI"],
            y=gdf["area"],
            c=gdf["LBVII"],
            cmap="magma_r",
            alpha=0.6,
            s=10
        )
        fig3.colorbar(
            sc, ax=ax3,
            label="Log Built–Vegetation Imbalance Index (LBVII)"
        )
        ax3.set_xlim(-0.05, 0.6)
        ax3.set_ylim(-0.05, 120000)
        ax3.set_xlabel("Vegetation Exposure (BVEI)")
        ax3.set_ylabel(r"Building footprint area ($m^2$)")
        ax3.yaxis.set_major_formatter(
            FuncFormatter(lambda x, pos: f"{x:,.0f}")
        )
        fig3.tight_layout()
        save_paper_figure(fig3, f"{prefix}fig_lbvii_scatter")
        plt.close(fig3)
        # Figure 4: LBVII map
        plot_map(
            gdf, "LBVII",
            stem=f"{prefix}fig_lbvii_map",
            cmap="RdYlGn",
            cmap_reverse=True,
            cvmin=None,
            cvmax=None,
            add_basemap=add_basemap
        )
    for city in CITY_CONFIG:
        plot_paper_figures(city, add_basemap=add_basemap)
