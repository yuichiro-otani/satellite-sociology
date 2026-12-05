"""SS-030: comparable ROI boundary/density/BVEI figures, no basemap needed."""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from scripts.roi_composition_and_park_sensitivity.robustness import make_windows


def plot_roi_figures(result_gdfs,city_config,roi_analysis,output_dir):
    out=Path(output_dir)/"roi_sensitivity_figures";out.mkdir(parents=True,exist_ok=True)
    cities=list(city_config)
    if len(cities)!=2:raise ValueError("This figure layout is designed for exactly two case-study cities")
    scale=2750.0
    bins=np.linspace(-scale,scale,75)
    grids=[]
    for city in cities:
        cfg=city_config[city]
        g=roi_analysis["frozen"][city].to_crs(cfg["crs"])
        win=make_windows(cfg,city)
        roi=win.loc[win.roi_id=="original_frozen","geometry"].iloc[0]
        c=roi.centroid
        cent=g.geometry.centroid
        x=cent.x.to_numpy()-c.x;y=cent.y.to_numpy()-c.y
        vals=g.BVEI.to_numpy(dtype=float)
        counts,_,_=np.histogram2d(x,y,bins=[bins,bins])
        good=np.isfinite(vals)
        weighted,_,_=np.histogram2d(x[good],y[good],bins=[bins,bins],weights=vals[good])
        hits,_,_=np.histogram2d(x[good],y[good],bins=[bins,bins])
        bvei=np.full(counts.shape,np.nan)
        np.divide(weighted,hits,out=bvei,where=hits>0)
        grids.append((city,g,win,c,counts,bvei))
    max_count=max(float(item[4].max()) for item in grids)
    allvals=np.concatenate([item[1].BVEI.dropna().to_numpy(dtype=float) for item in grids])
    color_min,color_max=np.nanquantile(allvals,[0.01,0.99])
    if color_max<=color_min:color_max=color_min+1e-6
    fig,axes=plt.subplots(2,2,figsize=(11.5,11),sharex=True,sharey=True,constrained_layout=True)
    im_d=im_b=None
    for i,(city,g,windows,center,counts,bvei) in enumerate(grids):
        for j,(arr,title) in enumerate([(counts,"Building density (counts per equal grid cell)"),(bvei,"Mean BVEI per grid cell")]):
            ax=axes[i,j]
            data=arr.T.astype(float)
            if j==0:
                data[data==0]=np.nan
                im=ax.imshow(data,origin="lower",extent=[-scale/1000,scale/1000,-scale/1000,scale/1000],
                             norm=LogNorm(vmin=1,vmax=max(2,max_count)),aspect="equal")
                im_d=im
            else:
                im=ax.imshow(data,origin="lower",extent=[-scale/1000,scale/1000,-scale/1000,scale/1000],
                             vmin=color_min,vmax=color_max,aspect="equal")
                im_b=im
            for _,r in windows.iterrows():
                if r.roi_id not in ("original_frozen","center_3km","north_3km","east_3km"):continue
                poly=r.geometry
                coords=np.asarray(poly.exterior.coords)
                x=(coords[:,0]-center.x)/1000;y=(coords[:,1]-center.y)/1000
                label=r.roi_id.replace("_"," ")
                ax.plot(x,y,linewidth=1.5 if r.roi_id=="original_frozen" else 1.0,
                        linestyle="-" if r.roi_id=="original_frozen" else "--",label=label)
            if i==0:ax.set_title(title)
            if j==0:ax.set_ylabel(city.title()+" | Northing from ROI center (km)")
            if i==1:ax.set_xlabel("Easting from ROI center (km)")
            ax.grid(False)
    axes[0,0].legend(loc="upper right",fontsize=7,framealpha=.85)
    fig.colorbar(im_d,ax=[axes[0,0],axes[1,0]],shrink=.8,label="Buildings / cell (log scale)")
    fig.colorbar(im_b,ax=[axes[0,1],axes[1,1]],shrink=.8,label="BVEI (shared color scale)")
    fig.savefig(out/"roi_boundary_density_bvei.png",dpi=200,bbox_inches="tight")
    plt.close(fig)

    fig,ax=plt.subplots(figsize=(9,5))
    low,high=np.nanquantile(allvals,[.001,.999]);ranges=np.linspace(low,high,70)
    for city,g,_,_,_,_ in grids:
        original=g.BVEI.to_numpy(dtype=float);original=original[np.isfinite(original)]
        ax.hist(original,bins=ranges,density=True,histtype="step",linewidth=1.6,
                label=f"{city} | original frozen")
        # Re-select central alternative using the same prepared ROI primary selection.
        from scripts.roi_composition_and_park_sensitivity.robustness import selection_points
        centwin=make_windows(city_config[city],city).set_index("roi_id").loc["center_3km"].geometry
        anchors=selection_points(g,city_config[city]["crs"])
        mask=np.array([centwin.covers(pt) for pt in anchors],dtype=bool)
        internal=g.loc[mask,"BVEI"].to_numpy(dtype=float)
        internal=internal[np.isfinite(internal)]
        ax.hist(internal,bins=ranges,density=True,histtype="step",linestyle="--",
                label=f"{city} | center 3km")
    ax.set_xlabel("BVEI");ax.set_ylabel("Density (shared bins)");ax.legend(frameon=False,fontsize=8)
    ax.set_title("BVEI distribution: frozen ROI versus nested 3-km observation windows")
    fig.tight_layout();fig.savefig(out/"roi_bvei_distributions.png",dpi=200);plt.close(fig)

    contrasts=roi_analysis["contrasts"]
    order=[row[0] for row in __import__("scripts.roi_composition_and_park_sensitivity.robustness", fromlist=["WINDOWS"]).WINDOWS]
    fig,axs=plt.subplots(1,2,figsize=(12,4.4),constrained_layout=True)
    for ax,metric in zip(axs,["BVEI","LBVII"]):
        subset=contrasts[contrasts.metric==metric].set_index("roi_id").reindex(order)
        ax.plot(range(len(order)),subset.ch_minus_sh_mean,marker="o",linewidth=1.4)
        ax.axhline(subset.loc["original_frozen","ch_minus_sh_mean"],linestyle="--",alpha=.6)
        ax.axhline(0,color="gray",linewidth=.7)
        ax.set_xticks(range(len(order)),[x.replace("_3km","").replace("_","\n") for x in order],rotation=30,ha="right")
        ax.set_title(f"Christchurch − Shinagawa: {metric} mean")
        ax.set_ylabel("Between-ROI difference")
    fig.savefig(out/"roi_between_city_contrasts.png",dpi=200);plt.close(fig)
    print("ROI figures:",out)
    return out
