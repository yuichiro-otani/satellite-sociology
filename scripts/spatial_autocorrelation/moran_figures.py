"""SS-038: plot Moran's I comparisons and observed/permutation null values."""
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np


def plot_moran_figures(moran_data,output_dir):
    out=Path(output_dir)/"moran_figures";out.mkdir(parents=True,exist_ok=True)
    r=moran_data["results"]
    p=moran_data["permutations"]
    fig,axs=plt.subplots(1,2,figsize=(10.5,4.5),constrained_layout=True)
    for ax,metric in zip(axs,["BVEI","LBVII"]):
        d=r[r.metric==metric]
        for i,variant in enumerate(["full50","ring50"]):
            dd=d[d.variant==variant].set_index("city")
            values=[dd.loc[c,"I"] for c in ["shinagawa","christchurch"]]
            pos=np.arange(2)+(i-.5)*.33
            ax.bar(pos,values,width=.33,label=variant)
        ax.axhline(0,linewidth=.8,color="gray")
        ax.set_xticks(range(2),["Shinagawa","Christchurch"])
        ax.set_title(metric+" — Global Moran's I")
        ax.set_ylabel("I")
        ax.legend(frameon=False)
    f=out/"moran_full_vs_ring.png";fig.savefig(f,dpi=200);plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(10,7.5),constrained_layout=True)
    for i,city in enumerate(["shinagawa","christchurch"]):
        for j,metric in enumerate(["BVEI","LBVII"]):
            ax=axs[i,j]
            for v in ["full50","ring50"]:
                d=p[(p.city==city)&(p.metric==metric)&(p.variant==v)].I_permuted
                o=r[(r.city==city)&(r.metric==metric)&(r.variant==v)].I.iloc[0]
                ax.hist(d,bins=35,histtype="step",density=True,linewidth=1.2,label=f"{v} null")
                ax.axvline(o,linewidth=1.2,linestyle="--",label=f"{v} observed")
            ax.set_title(f"{city} / {metric}")
            ax.set_xlabel("Moran's I")
            ax.legend(fontsize=7,frameon=False)
    f=out/"moran_permutation_distributions.png";fig.savefig(f,dpi=200);plt.close(fig)
    print("Moran figures:",out)
    return out
