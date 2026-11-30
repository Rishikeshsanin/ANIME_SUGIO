"""Reproducible engineering smoke benchmark; not a user relevance study."""
import argparse
import json
import resource
import statistics
import time
from pathlib import Path
from sugio.service import Catalog

def main():
    p=argparse.ArgumentParser();p.add_argument("catalog",type=Path);args=p.parse_args()
    start=time.perf_counter();c=Catalog(args.catalog);init=time.perf_counter()-start
    seeds=[1,21,1535,30276,20]
    valid=[i for i in seeds if i in c.by_id and not c.adult[c.by_id[i]]]
    if not valid:raise RuntimeError("No benchmark seeds available")
    times=[];rows=[]
    for aid in valid:
        t=time.perf_counter();r=c.recommend([aid]);times.append((time.perf_counter()-t)*1000)
        assert all(x["id"]!=aid for x in r) and len({x["id"] for x in r})==len(r)
        assert r==c.recommend([aid])
        rows.append({"seed_id":aid,"returned":len(r),"mean_content_similarity":round(statistics.mean(x["relevance"] for x in r),4) if r else None})
    print(json.dumps({"catalog":str(args.catalog),"rows":len(c.df),"startup_seconds":round(init,3),
        "recommendation_ms_median":round(statistics.median(times),2),"recommendation_ms_max":round(max(times),2),
        "peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"queries":rows,
        "limitation":"Runner-specific latency and deterministic smoke only; not measured user relevance."},indent=2))
if __name__=="__main__":main()
