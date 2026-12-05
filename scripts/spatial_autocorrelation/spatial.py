"""SS-034--037: global Moran's I, fixed kNN weights and permutation tests.

No network, frozen data untouched. 99 permutations for pilot ONLY; 999 for final.
Requires scipy, numpy, geopandas and pandas already used by the research notebook.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

SPEC={
    "version":"SS034_20261119_v1",
    "analysis_units":"building polygons (centroids for neighbor coordinates)",
    "measures":["BVEI","LBVII"],
    "acquisitions":"one prespecified baseline scene per city from CITY_CONFIG",
    "weight_type":"directed 8-nearest-neighbor binary weights, row-standardized (w_ij=1/8)",
    "k":8,
    "centroid_crs":"projected local metric CRS from CITY_CONFIG; no raw longitude/latitude distances",
    "self_neighbor":"excluded",
    "coincident_centroids":"allow zero distance neighbors, but exclude same row; report distance diagnostics",
    "missing_values":"drop metric rows with NaN/inf; for ring comparison, matched complete-case sample for same metric",
    "test":"unrestricted random permutation of observed values over fixed coordinates and fixed W",
    "permutations_final":999,
    "permutations_pilot":99,
    "alpha":0.05,
    "seed":20261120,
    "p_two_sided":"+1 correction; distance from theoretical randomization expectation -1/(n-1)",
    "p_upper":"+1 correction; permuted I >= observed I",
    "interpretation":"global positive spatial association, not local cluster detection or a social mechanism",
    "ring":"same IDs and same W within each metric, using paired ring measurements",
}


def load_ring(path:Path, frozen):
    if not path.exists(): raise FileNotFoundError(f"Ring CSV missing: {path}")
    needed=["id","BVEI","LBVII","BVEI_ring","LBVII_ring"]
    r=pd.read_csv(path,usecols=needed)
    if r.id.duplicated().any(): raise ValueError(f"Duplicate IDs in {path}")
    if frozen.id.duplicated().any(): raise ValueError("Duplicate building IDs in frozen baseline")
    matched=frozen[["id","BVEI","LBVII"]].merge(
        r.rename(columns={"BVEI":"BVEI_paired","LBVII":"LBVII_paired"}),
        on="id",how="left",validate="one_to_one",indicator=True)
    if not (matched._merge=="both").all():
        raise ValueError(f"Ring evidence misses {(matched._merge != 'both').sum()} frozen IDs")
    # Paired baseline must be same BVEI as current frozen original.
    for name in ["BVEI","LBVII"]:
        a=pd.to_numeric(matched[name],errors="coerce").to_numpy()
        b=pd.to_numeric(matched[f"{name}_paired"],errors="coerce").to_numpy()
        if not np.allclose(a,b,rtol=1e-7,atol=1e-7,equal_nan=True):
            worst=float(np.nanmax(np.abs(a-b)))
            raise ValueError(f"{path}: paired {name} baseline differs from frozen notebook (max {worst:.5g}); don't compare mismatched runs")
    return matched


def _neighbors(xy:np.ndarray,k:int):
    if len(xy)<=k:raise ValueError(f"Need >{k} buildings, got {len(xy)}")
    if not np.isfinite(xy).all():raise ValueError("Non-finite centroid coordinates")
    tree=cKDTree(xy)
    # Oversample to make exclusion of self robust to repeated coordinates/ties.
    query_k=min(len(xy), k+12)
    d,inds=tree.query(xy,k=query_k,workers=-1)
    if inds.ndim==1:inds=inds[:,None];d=d[:,None]
    neighbors=np.empty((len(xy),k),dtype=np.int32)
    kthdist=np.empty(len(xy),dtype=np.float64)
    for i in range(len(xy)):
        sel=(inds[i]!=i)
        if np.count_nonzero(sel)<k:raise ValueError(f"Cannot find {k} nonself neighbors for row {i}")
        neighbors[i]=inds[i,sel][:k]
        kthdist[i]=d[i,sel][k-1]
    if np.any(neighbors==np.arange(len(xy),dtype=np.int32)[:,None]):
        raise AssertionError("Self-neighbor found")
    return neighbors,kthdist


def _I(z:np.ndarray,indices:np.ndarray)->float:
    denom=float(np.dot(z,z))
    if denom<=0: raise ValueError("No nonzero variance, Moran's I undefined")
    # Because each row sums to one, n/S0 = 1.
    return float(np.dot(z,z[indices].mean(axis=1))/denom)


def _rng_seed(city:str,metric:str,base_seed:int)->int:
    h=hashlib.sha256((city+'|'+metric).encode()).digest()
    return (base_seed + int.from_bytes(h[:4],'big')) % (2**32)


def moran_test(values, xy, ids, city, metric, k=8, permutations=999, seed=20261120):
    if permutations<19:raise ValueError("Use at least 19 permutations for exploratory tests")
    values=np.asarray(values,dtype=float)
    xy=np.asarray(xy,dtype=float)
    if len(xy)!=len(values):raise ValueError("Coordinates length mismatch")
    if not np.isfinite(values).all():raise ValueError("Call with complete-case matched values")
    n=len(values)
    z=values-values.mean()
    if not np.any(z): raise ValueError("Constant values, Moran's I undefined")
    knn, d8=_neighbors(xy,k)
    obs=_I(z,knn)
    actual_seed=_rng_seed(city,metric,seed)
    rng=np.random.default_rng(actual_seed)
    perm=np.empty(permutations,dtype=np.float64)
    for j in range(permutations):perm[j]=_I(rng.permutation(z),knn)
    expected=-1/(n-1)
    p_upper=(1+int(np.sum(perm >= obs)))/(permutations+1)
    p_two=(1+int(np.sum(np.abs(perm-expected)>=abs(obs-expected))))/(permutations+1)
    arr=np.column_stack((ids,np.round(xy,5))).astype(str)
    checksum=hashlib.sha256('\n'.join('|'.join(x) for x in arr).encode()).hexdigest()
    summary={"city":city,"metric":metric,"n":n,"I":obs,"expected_I":expected,
             "perm_mean":float(perm.mean()),"perm_sd":float(perm.std(ddof=1)),
             "zscore_empirical":float((obs-perm.mean())/perm.std(ddof=1)) if perm.std(ddof=1)>0 else np.nan,
             "p_upper":p_upper,"p_two_sided":p_two,"permutations":int(permutations),
             "k":k,"weight":"kNN_directed_row_standardized", "seed":actual_seed,
             "kth_neighbor_distance_m_median":float(np.median(d8)),
             "kth_neighbor_distance_m_p95":float(np.quantile(d8,.95)),
             "zero_distance_kth_n":int((d8==0).sum()),
             "sample_fingerprint_sha256":checksum}
    return summary,perm,knn,z


def preflight(result_gdfs:dict,city_config:dict,evidence_dir=None):
    evidence=Path(evidence_dir) if evidence_dir else Path(__file__).resolve().parents[2]/"outputs"/"generated"/"ring"
    rows=[]
    for city,cfg in city_config.items():
        g=result_gdfs[city][cfg["baseline_date"]]
        if "id" not in g.columns:raise ValueError(f"{city}: id column absent")
        if not g.crs:raise ValueError(f"{city}: CRS missing")
        ring=load_ring(evidence/f"ring_buffer_{city}.csv",g)
        for metric in ("BVEI","LBVII"):
            nvalid=int(np.isfinite(pd.to_numeric(ring[metric],errors="coerce")) .sum())
            nboth=int((np.isfinite(pd.to_numeric(ring[metric],errors="coerce")) &
                       np.isfinite(pd.to_numeric(ring[f"{metric}_ring"],errors="coerce"))).sum())
            rows.append({"city":city,"metric":metric,"baseline_date":cfg["baseline_date"],
                         "frozen_n":len(g),"nonmissing_full":nvalid,"paired_ring_valid":nboth,
                         "ring_csv":str(evidence/f"ring_buffer_{city}.csv"),"metric_crs":cfg["crs"]})
    return pd.DataFrame(rows)


def run_moran(result_gdfs:dict,city_config:dict,output_dir:str|Path,
              permutations:int=999,evidence_dir:str|Path|None=None,k:int=8,seed:int=20261120):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    evidence=Path(evidence_dir) if evidence_dir else Path(__file__).resolve().parents[2]/"outputs"/"generated"/"ring"
    result=[];dist=[];comparisons=[]
    for city,cfg in city_config.items():
        frozen=result_gdfs[city][cfg["baseline_date"]].to_crs(cfg["crs"])
        ring=load_ring(evidence/f"ring_buffer_{city}.csv",frozen)
        # merge preserves frozen geometry row order and IDs; ring merge preserves frozen order
        centroid=frozen.geometry.centroid
        allxy=np.c_[centroid.x.to_numpy(),centroid.y.to_numpy()]
        for metric in ("BVEI","LBVII"):
            orig=pd.to_numeric(ring[metric],errors="coerce").to_numpy(dtype=float)
            rv=pd.to_numeric(ring[f"{metric}_ring"],errors="coerce").to_numpy(dtype=float)
            mask=np.isfinite(orig)&np.isfinite(rv)&np.isfinite(allxy).all(axis=1)
            ids=ring.loc[mask,"id"].astype(str).to_numpy()
            xy=allxy[mask]
            # Both measured variants use SAME sample and SAME W; share deterministic seed/permutation schedule.
            summaries=[]
            for variant,vals in [("full50",orig[mask]),("ring50",rv[mask])]:
                note=f"{city}/{metric}/{variant}: {mask.sum():,} matched buildings, {permutations} permutations"
                print(note,flush=True)
                info,p,knn,z=moran_test(vals,xy,ids,city,metric,k,permutations,seed)
                info.update({"variant":variant,"baseline_date":cfg["baseline_date"],
                             "sample":"same_complete_case_between_full_and_ring",
                             "alpha":0.05})
                result.append(info);summaries.append(info)
                dist.extend({"city":city,"metric":metric,"variant":variant,
                             "permutation":j+1,"I_permuted":float(v)}
                            for j,v in enumerate(p))
            comparisons.append({"city":city,"metric":metric,"n_paired":int(mask.sum()),
                                "I_full50":summaries[0]["I"],"I_ring50":summaries[1]["I"],
                                "I_ring_minus_full":summaries[1]["I"]-summaries[0]["I"],
                                "p_two_full":summaries[0]["p_two_sided"],
                                "p_two_ring":summaries[1]["p_two_sided"],
                                "note":"descriptive delta only; no paired test of change in I"})
    results=pd.DataFrame(result)
    perm=pd.DataFrame(dist)
    comp=pd.DataFrame(comparisons)
    prefix="moran_pilot" if permutations<999 else "moran"
    results.to_csv(out/f"{prefix}_results.csv",index=False)
    perm.to_csv(out/f"{prefix}_permutations.csv",index=False)
    comp.to_csv(out/f"{prefix}_comparison.csv",index=False)
    (out/f"{prefix}_spec.json").write_text(json.dumps({**SPEC,"actual_permutations":permutations,
                                       "actual_k":k,"actual_seed":seed},indent=2),encoding="utf8")
    return {"results":results,"permutations":perm,"comparison":comp}
