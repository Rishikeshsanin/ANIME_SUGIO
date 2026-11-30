"""Offline reproducible relevance proxy, not user preference accuracy.

Related IDs are not labeled recommendations: many are franchise links.
Evaluate a fixed sample of seeds with known eligible links, without using
the relation IDs during ranking. Report both the ranker and a deterministic
genre-only baseline. Do not tune on this evaluation sample.
"""
import argparse
import json
from pathlib import Path
import random
import statistics
from sugio.service import Catalog

def main():
    p=argparse.ArgumentParser()
    p.add_argument("catalog",type=Path)
    p.add_argument("--sample",type=int,default=48)
    p.add_argument("--output",type=Path,default=Path("qa-screenshots/relevance-proxy.json"))
    args=p.parse_args()
    if not 1<=args.sample<=100:raise ValueError("Sample size must be 1–100")
    c=Catalog(args.catalog)
    eligible=[]
    for aid,i in c.by_id.items():
        if c.adult[i]:continue
        truth={x for x in c.list_field(i,"related_ids") if type(x) is int and x!=aid and x in c.by_id and not c.adult[c.by_id[x]]}
        if truth:eligible.append((aid,i,truth))
    if len(eligible)<args.sample:raise ValueError("Not enough labeled seeds")
    selected=random.Random(202647).sample(sorted(eligible,key=lambda x:x[0]),args.sample)
    records=[]
    for aid,i,truth in selected:
        output=c.recommend([aid],count=24)
        ranked=[x["id"] for x in output]
        assert len(ranked)==len(set(ranked)) and aid not in ranked and len(ranked)<=24
        assert all(not c.adult[c.by_id[j]] for j in ranked)
        genres=c.genre_sets[i]
        baseline=[]
        for j,other in enumerate(c.genre_sets):
            if j==i or c.adult[j] or not genres&other:continue
            baseline.append((len(genres&other)/len(genres|other),int(c.df.anime_id.iat[j])))
        baseline.sort(key=lambda pair:(-pair[0],pair[1]))
        naive=[x[1] for x in baseline[:24]]
        def metrics(ids):
            found=truth.intersection(ids)
            rank=next((k+1 for k,x in enumerate(ids) if x in truth),None)
            return {"hit":int(bool(found)),"recall":len(found)/len(truth),"rr":1/rank if rank else 0}
        records.append({"seed_id":aid,"known_related":len(truth),"returned":len(ranked),"ranker":metrics(ranked),"genre_only":metrics(naive)})
    def aggregate(method):
        return {key:round(statistics.mean(row[method][key] for row in records),4) for key in ("hit","recall","rr")}
    result={"catalog":c.manifest.get("release") if c.manifest else str(args.catalog),"eligible_seeds":len(eligible),
        "sample":len(records),"k":24,"ranker":aggregate("ranker"),"genre_only":aggregate("genre_only"),
        "nonempty_rate":round(statistics.mean(bool(row["returned"]) for row in records),4),
        "limitations":"Related-title retrieval proxy, not enjoyment or human relevance. Franchise relations can favor sequel similarity while diversity reranking intentionally suppresses duplicates. No claimed accuracy threshold.",
        "records":records}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
if __name__=="__main__":main()
