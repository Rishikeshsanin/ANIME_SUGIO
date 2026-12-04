"""Fixed, disjoint related-title retrieval comparison. No tuning on test labels."""
import argparse,json,random,resource,statistics,time
from pathlib import Path
from sugio.service import Catalog
from sugio.latent import LatentRanker

def main():
    p=argparse.ArgumentParser()
    p.add_argument("catalog",type=Path)
    p.add_argument("--output",type=Path,default=Path("latent-evidence/results.json"))
    args=p.parse_args()
    c=Catalog(args.catalog)
    eligible=[]
    for aid,i in c.by_id.items():
        if c.adult[i]:continue
        truth={x for x in c.list_field(i,"related_ids") if type(x) is int and x!=aid and x in c.by_id and not c.adult[c.by_id[x]]}
        if truth:eligible.append((aid,truth))
    eligible.sort(key=lambda x:x[0])
    prior={aid for aid,_ in random.Random(202647).sample(eligible,48)}
    selected=random.Random(202648).sample([x for x in eligible if x[0] not in prior],60)
    t=time.perf_counter();hybrid=LatentRanker(c,32);fit_seconds=time.perf_counter()-t
    records=[]
    for aid,truth in selected:
        row={"seed_id":aid,"known_related":len(truth)}
        for name,ranker in [("tfidf",c),("hybrid",hybrid)]:
            t=time.perf_counter();items=ranker.recommend([aid],count=24);elapsed=(time.perf_counter()-t)*1000
            ids=[x["id"] for x in items]
            assert len(ids)==len(set(ids)) and aid not in ids and all(not c.adult[c.by_id[x]] for x in ids)
            rank=next((k+1 for k,x in enumerate(ids) if x in truth),None)
            row[name]={"hit":int(rank is not None),"recall":len(truth.intersection(ids))/len(truth),"rr":1/rank if rank else 0,"ms":elapsed,"returned":len(ids)}
        records.append(row)
    def metrics(name):
        return {**{k:round(statistics.mean(r[name][k] for r in records),4) for k in ("hit","recall","rr")},"median_ms":round(statistics.median(r[name]["ms"] for r in records),2),"nonempty_rate":round(statistics.mean(bool(r[name]["returned"]) for r in records),4)}
    baseline,experimental=metrics("tfidf"),metrics("hybrid")
    result={"sample":60,"k":24,"prior_seeds_excluded":len(prior),"dimensions":hybrid.dimensions,"fit_seconds":round(fit_seconds,3),"vector_bytes":hybrid.vectors.nbytes,"explained_variance":round(hybrid.explained_variance,4),"peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"tfidf":baseline,"hybrid":experimental,"limitations":"Untyped related-title retrieval proxy, not human preference prediction. Corpus-trained LSA, no external pretrained language model. No deployment decision without separate runtime and relevance review.","records":records}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
if __name__=="__main__":main()
