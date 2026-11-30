"""CPU-only discovery and ranking. All public identities are catalog IDs."""
from pathlib import Path
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .engine import AnimeEngine, clean_genres, franchise_key, safe_float, safe_int

class Catalog:
    def __init__(self,path:Path):
        self.engine=AnimeEngine(path)
        self.df=self.engine.df
        ids=self.df.anime_id.tolist()
        if any(i<=0 for i in ids) or len(ids)!=len(set(ids)):
            raise ValueError("Catalog identifiers must be positive and unique")
        self.by_id={int(i):n for n,i in enumerate(ids)}
        self.titles=self.df.name.str.casefold().tolist()
        self.aliases={"attack on titan":"shingeki no kyojin","demon slayer":"kimetsu no yaiba","my hero academia":"boku no hero academia"}
        self.adult=np.array([bool(set(clean_genres(g)) & {"Hentai","Erotica","Rx"}) for g in self.df.genre])
    def index(self,anime_id):
        if anime_id not in self.by_id: raise KeyError("Anime not found")
        return self.by_id[anime_id]
    def item(self,i):
        r=self.df.iloc[i]
        return {"id":int(r.anime_id),"title":str(r["name"]),"genres":clean_genres(r.genre),"format":str(r.type),"episodes":safe_int(r.episodes) or None,"rating":safe_float(r.rating) or None,"members":safe_int(r.members)}
    def search(self,q="",genre="",format="",limit=24,offset=0):
        q=q.strip().casefold()
        q=self.aliases.get(q,q)
        ranked=[]
        for i,title in enumerate(self.titles):
            if self.adult[i] or (q and q not in title): continue
            row=self.df.iloc[i]
            if genre and genre not in clean_genres(row.genre): continue
            if format and row.type!=format: continue
            ranked.append((i,(2 if title==q else 1 if title.startswith(q) else 0,float(row.rating),int(row.members))))
        ranked.sort(key=lambda x:x[1],reverse=True)
        return {"items":[self.item(i) for i,_ in ranked[offset:offset+limit]],"total":len(ranked)}
    def recommend(self,seeds,exclude=(),negative=(),count=24,variety=.65,genre="",format="",max_episodes=None):
        if not seeds: raise ValueError("Choose at least one favorite")
        indices=[self.index(i) for i in dict.fromkeys(seeds)]
        if any(self.adult[i] for i in indices): raise ValueError("Explicit catalog entries are not supported")
        matrix=self.engine.matrix
        similarity=cosine_similarity(matrix[indices],matrix)
        scores=similarity.mean(axis=0)
        strongest=similarity.max(axis=0)
        neg_idx=[self.index(i) for i in dict.fromkeys(negative)]
        penalty=cosine_similarity(matrix[neg_idx],matrix).max(axis=0) if neg_idx else np.zeros(len(self.df))
        score=.78*scores+.15*strongest+.07*self.engine.quality_norm-.18*penalty
        excluded=set(seeds)|set(exclude)|set(negative)
        candidates=[]
        for i in np.argsort(-score,kind="stable")[:1000]:
            r=self.df.iloc[i]
            if self.adult[i] or int(r.anime_id) in excluded or strongest[i]<.25 or score[i]<=0: continue
            if genre and genre not in clean_genres(r.genre): continue
            if format and r.type!=format: continue
            if max_episodes is not None and (not safe_int(r.episodes) or safe_int(r.episodes)>max_episodes): continue
            candidates.append(int(i))
            if len(candidates)>=300: break
        if not candidates:return []
        pair=cosine_similarity(matrix[candidates],matrix[candidates])
        chosen=[]; seen={}; out=[]
        while len(out)<count:
            best=None; best_score=-1e9
            for pos,i in enumerate(candidates):
                if pos in chosen: continue
                key=franchise_key(self.titles[i]) or self.titles[i]
                if seen.get(key,0)>=2:continue
                adjusted=float(score[i])-(.03+.12*variety)*(float(pair[pos,chosen].max()) if chosen else 0)-.08*seen.get(key,0)
                if adjusted>best_score:best,best_score=pos,adjusted
            if best is None:break
            i=candidates[best];chosen.append(best)
            key=franchise_key(self.titles[i]) or self.titles[i];seen[key]=seen.get(key,0)+1
            nearest=indices[int(np.argmax(similarity[:,i]))]
            shared=sorted(set(clean_genres(self.df.iloc[nearest].genre)) & set(clean_genres(self.df.iloc[i].genre)))
            out.append({**self.item(i),"relevance":round(float(scores[i]),3),"rank_score":round(best_score,4),"reason":f"Closest to {self.df.iloc[nearest]['name']}"+("; shared "+", ".join(shared[:4]) if shared else "; shared catalog features")})
        return out
