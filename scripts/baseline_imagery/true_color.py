"""Figure 2: true-color Sentinel-2 image using the frozen scene identifiers.
Local visual rasters are preferred. Live STAC access is opt-in.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scripts.config import CITY_CONFIG

def plot_true_color(audit_csv, raster_dir, output_dir, allow_download=False):
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds
    import requests
    audit=pd.read_csv(audit_csv); out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    for city,cfg in CITY_CONFIG.items():
        day=cfg['baseline_date']; scene=audit.loc[(audit.city==city)&(audit.date==day)&(audit.region=='ROI'),'scene_id']
        if len(scene)!=1: raise ValueError('Expected one frozen baseline scene per city')
        scene=scene.iloc[0]; local=Path(raster_dir)/f'{scene}_visual.tif'
        if local.is_file(): source=str(local)
        elif allow_download:
            r=requests.get('https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/'+scene,timeout=45); r.raise_for_status(); item=r.json()
            if item['id']!=scene: raise ValueError('STAC scene mismatch')
            source=item['assets']['visual']['href']
        else: raise FileNotFoundError(local)
        s,w,n,e=cfg['bbox']
        with rasterio.open(source) as src:
            bounds=transform_bounds('EPSG:4326',src.crs,w,s,e,n)
            data=src.read(window=from_bounds(*bounds,transform=src.transform).round_offsets().round_lengths())
        def normalize(band):
            band=band.astype(np.float32); valid=band[np.isfinite(band)]
            if not valid.size: return np.zeros_like(band)
            lo,hi=np.percentile(valid,[2,98]); return np.clip((band-lo)/(hi-lo+1e-5),0,1)
        rgb=np.stack([normalize(data[i]) for i in range(3)],axis=-1)
        fig,ax=plt.subplots(figsize=(7,7)); ax.imshow(rgb); ax.set_axis_off(); fig.tight_layout(pad=0)
        fig.savefig(out/f'{city}.truecolor.image.{day}.png',dpi=300,bbox_inches='tight',pad_inches=0); plt.close(fig)
