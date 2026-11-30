"""Equal-person, weakest-member-aware recommendations using existing CPU vectors.
Scores are catalog content similarities, never enjoyment probabilities.
Group selections are request-scoped, not persisted.
"""
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .engine import franchise_key

def group_recommend(catalog, groups, exclude=(), count=12, max_episodes=None, max_minutes=None, variety=.65):
    if not 2<=len(groups)<=4 or any(not 1<=len(group)<=5 for group in groups):
        raise ValueError("Choose 2–4 people and 1–5 favorites each")
    indices=[[catalog.index(aid) for aid in dict.fromkeys(group)] for group in groups]
    if any(catalog.adult[i] for group in indices for i in group):
        raise ValueError("Restricted title is not supported")
    matrix=catalog.engine.matrix
    fits=np.vstack([cosine_similarity(matrix[group],matrix).mean(axis=0) for group in indices])
    minimum=fits.min(axis=0)
    average=fits.mean(axis=0)
    # Equal weight per participant regardless of number of favorites.
    score=.65*minimum+.35*average
    blocked=set(exclude)|{aid for group in groups for aid in group}
    candidates=[]
    for i in np.argsort(-score,kind="stable"):
        if catalog.adult[i] or int(catalog.df.anime_id.iat[i]) in blocked or minimum[i]<.12 or average[i]<.25:continue
        episodes=catalog.episodes[i]
        if max_episodes is not None and (not np.isfinite(episodes) or episodes<=0 or episodes>max_episodes):continue
        if max_minutes is not None:
            from .engine import safe_int
            seconds=safe_int(catalog.optional(i,"duration_seconds"))
            if not np.isfinite(episodes) or episodes<=0 or seconds<=0 or episodes*seconds>max_minutes*60:continue
        candidates.append(int(i))
        if len(candidates)>=180:break
    if not candidates:return []
    pair=cosine_similarity(matrix[candidates],matrix[candidates])
    keys=[franchise_key(catalog.titles[i]) or catalog.titles[i] for i in candidates]
    used=set();chosen=[];seen={};out=[]
    while len(out)<count:
        best=None;best_score=-1e9
        for pos,i in enumerate(candidates):
            if pos in used or seen.get(keys[pos],0)>=2:continue
            redundancy=float(pair[pos,chosen].max()) if chosen else 0
            value=float(score[i])-(.03+.09*variety)*redundancy-.05*seen.get(keys[pos],0)
            if value>best_score:best,best_score=pos,value
        if best is None:break
        i=candidates[best];used.add(best);chosen.append(best);seen[keys[best]]=seen.get(keys[best],0)+1
        out.append({**catalog.item(i),"group_score":round(float(score[i]),4),"weakest_fit":round(float(minimum[i]),4),
                    "mean_fit":round(float(average[i]),4),"member_fits":[round(float(v),4) for v in fits[:,i]],
                    "rank_score":round(best_score,4)})
    return out
