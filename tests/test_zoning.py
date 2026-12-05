"""Offline synthetic test of source mapping, geometry join and exploratory contrast.
No real zoning or research BVEI values are used.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile
import pandas as pd
import geopandas as gpd
from shapely.geometry import box
from scripts.land_use_zoning.zoning import load_tokyo_zip, normalize_tokyo, normalize_ccc, join_city, aggregate


def test_offline_geometry_join():
    with TemporaryDirectory() as t:
        root = Path(t)
        tok = gpd.GeoDataFrame({"TUP3F1": [1, 9]},
                    geometry=[box(139.710, 35.590, 139.735, 35.628),
                              box(139.735, 35.590, 139.750, 35.628)],
                    crs="EPSG:4326").to_crs("EPSG:6677")
        shp = root / "用途地域_R070331.shp"
        tok.to_file(shp, encoding="utf-8")
        zfile = root / "tokyo.zip"
        with zipfile.ZipFile(zfile, "w") as z:
            for p in root.glob("用途地域_R070331.*"):
                z.write(p, arcname=p.name)
        tok = normalize_tokyo(load_tokyo_zip(zfile))
        cc = gpd.GeoDataFrame({"DPZoneID": [10, 11],
                           "Type": ["Residential Suburban", "Commercial Central City Business"],
                           "TypeGroup": ["Residential", "Commercial"],
                           "LegalStatus": ["Operative", "Operative"],
                           "CreatedByPlanChangeIdentifier": ["a", "b"],
                           "CreateDate": [None, None], "LastEditDate": [None, None]},
                          geometry=[box(172.590, -43.548, 172.616, -43.510),
                                    box(172.616, -43.548, 172.650, -43.510)],
                          crs="EPSG:4326")
        cc = normalize_ccc(cc)
        cities = [
            ("shinagawa", tok, [(139.720, 35.601), (139.740, 35.602)], [0.2, 0.1]),
            ("christchurch", cc, [(172.600, -43.531), (172.630, -43.530)], [0.3, 0.2])]
        frames = []
        for city, zones, coords, scores in cities:
            b = gpd.GeoDataFrame({"id": [f"{city}-{i}" for i in range(2)]},
                geometry=gpd.points_from_xy([p[0] for p in coords], [p[1] for p in coords]),
                crs="EPSG:4326")
            metrics = pd.DataFrame({"id": b.id, "BVEI": scores, "area": [150, 250]})
            out, qa = join_city(b, metrics, zones, city)
            assert qa["n_zoning_unmatched"] == 0
            assert qa["n_bvei_missing"] == 0
            assert len(out) == 2
            assert set(out.zone_group) == {"Residential", "Commercial"}
            frames.append(out)
        summary, h = aggregate(frames)
        assert set(h.city) == {"shinagawa", "christchurch"}
        assert (h.n_residential == 1).all() and (h.n_commercial == 1).all()
        assert ((h.observed_delta_res_minus_com - 0.1).abs() < 1e-8).all()

if __name__ == "__main__":
    test_offline_geometry_join()
    print("PASS: official-format Tokyo ZIP parse, CCC normalization, spatial join, exploratory contrast")
