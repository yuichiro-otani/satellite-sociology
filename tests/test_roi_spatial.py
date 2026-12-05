"""Self-contained synthetic smoke test; does not touch the user's real data."""
import tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import box
from scripts.roi_composition_and_park_sensitivity.robustness import run_roi_analysis,prepare_roi,make_windows
from scripts.spatial_autocorrelation.spatial import run_moran,preflight
from scripts.roi_composition_and_park_sensitivity.roi_figures import plot_roi_figures
from scripts.spatial_autocorrelation.moran_figures import plot_moran_figures

cfg={
 "shinagawa":{"bbox":(35.58664,139.70251,35.63170,139.75783),"crs":"EPSG:32654","baseline_date":"2025-09-08"},
 "christchurch":{"bbox":(-43.55246,172.58930,-43.50754,172.65126),"crs":"EPSG:32759","baseline_date":"2026-02-01"},
}

def setup(root):
    ev=root/"evidence";ev.mkdir()
    cities={}
    for j,(city,conf) in enumerate(cfg.items()):
        rng=np.random.default_rng(j+30)
        roi=make_windows(conf,city).iloc[0].geometry
        n=900+j*100
        cx,cy=roi.centroid.x,roi.centroid.y
        x=cx+rng.uniform(-2050,2050,n)
        y=cy+rng.uniform(-2050,2050,n)
        geometry=[box(a-3,b-3,a+3,b+3) for a,b in zip(x,y)]
        g=gpd.GeoDataFrame({"id":[f"{city}_{i}" for i in range(n)],
                            "BVEI":np.clip(.2+.01*np.sin((x-cx)/250)+rng.normal(0,.03,n),0,1),
                            "area":np.repeat(36.,n)},geometry=geometry,crs=conf["crs"])
        g["LBVII"]=np.log(g.area/(g.BVEI+.001))
        cities[city]={conf["baseline_date"]:g}
        ring=g[["id","BVEI","LBVII"]].copy()
        ring["BVEI_ring"] = ring.BVEI + rng.normal(0,.002,n)
        ring["LBVII_ring"] = np.log(g.area/(ring.BVEI_ring+.001))
        ring.to_csv(ev/f"ring_buffer_{city}.csv",index=False)
        if city=="christchurch":
            p=pd.DataFrame({"building_id":g.id,"buffer50_intersects_park":rng.random(n)<.025})
            p.to_csv(ev/"ss024_hagley_park_building_flags.csv",index=False)
    return cities,ev


def test_roi_and_moran_synthetic():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        data,ev=setup(root)
        assert len(prepare_roi(cfg))==14
        roi=run_roi_analysis(data,cfg,root/"output",ev)
        assert len(roi["summary"])==42
        assert len(roi["contrasts"])==14
        assert len(roi["composition"])==14
        assert (root/"output"/"roi_windows.geojson").exists()
        plot_roi_figures(data,cfg,roi,root/"output")
        check=preflight(data,cfg,ev)
        assert (check.paired_ring_valid>100).all()
        r=run_moran(data,cfg,root/"output",permutations=29,evidence_dir=ev,k=8)
        assert len(r["results"])==8
        assert len(r["comparison"])==4
        assert len(r["permutations"])==29*8
        assert r["results"].p_two_sided.between(0,1).all()
        plot_moran_figures(r,root/"output")
        print("SYNTHETIC_TEST_OK")

if __name__=="__main__":test_roi_and_moran_synthetic()


def test_roi_regenerates_park_flags(tmp_path):
    data, ev = setup(tmp_path)
    cc = data["christchurch"][cfg["christchurch"]["baseline_date"]]
    polygon = cc.geometry.iloc[0].buffer(100)
    parks = gpd.GeoDataFrame({"ParkName": ["Hagley Park"]}, geometry=[polygon], crs=cc.crs)
    park_path = tmp_path / "parks.geojson"
    parks.to_crs(4326).to_file(park_path, driver="GeoJSON")
    (ev / "ss024_hagley_park_building_flags.csv").unlink()
    out = tmp_path / "generated"
    result = run_roi_analysis(data, cfg, out, park_geojson=park_path)
    flags = pd.read_csv(out / "hagley_park_building_flags.csv")
    assert len(flags) == len(cc)
    expected = cc.geometry.buffer(50).intersects(polygon).to_numpy()
    assert np.array_equal(flags.buffer50_intersects_park.to_numpy(), expected)
    assert len(result["contrasts"]) == 14
