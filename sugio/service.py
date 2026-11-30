"""CPU-only discovery and ranking. All public identities are catalog IDs."""
from pathlib import Path
import re
import unicodedata
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .engine import AnimeEngine, clean_genres, franchise_key, safe_float, safe_int

def normalize_title(value):
    text=unicodedata.normalize('NFKC',str(value)).casefold()
    return ' '.join(re.sub(r'[^\w]+',' ',text,flags=re.UNICODE).split())

class Catalog:
    def __init__(self,path:Path):
        self.engine=AnimeEngine(path)
        self.df=self.engine.df
        ids=self.df.anime_id.tolist()
        if any(i<=0 for i in ids) or len(ids)!=len(set(ids)):
            raise ValueError("Catalog identifiers must be positive and unique")
        self.by_id={int(i):n for n,i in enumerate(ids)}
        self.titles=[normalize_title(v) for v in self.df.name]
        self.genre_sets=[set(clean_genres(g)) for g in self.df.genre]
        self.formats=self.df.type.to_numpy()
        self.ratings=self.df.rating.to_numpy(dtype=float)
        self.members=self.df.members.to_numpy(dtype=int)
        self.episodes=self.df.episodes_num.to_numpy(dtype=float)
        self.aliases={"attack on titan":"shingeki no kyojin","demon slayer":"kimetsu no yaiba","my hero academia":"boku no hero academia"}
        self.adult=np.array([bool(set(clean_genres(g)) & {"Hentai","Erotica","Rx"}) for g in self.df.genre])
    def index(self,anime_id):
        if anime_id not in self.by_id: raise KeyError("Anime not found")
        return self.by_id[anime_id]
    def item(self,i):
        r=self.df.iloc[i]
        return {"id":int(r.anime_id),"title":str(r["name"]),"genres":clean_genres(r.genre),"format":str(r.type),"episodes":safe_int(r.episodes) or None,"rating":safe_float(r.rating) or None,"members":safe_int(r.members)}
    def search(self,q="",genre="",format="",limit=24,offset=0):
        q=normalize_title(q)
        q=self.aliases.get(q,q)
        ranked=[]
        tokens=q.split()
        for i,title in enumerate(self.titles):
            if self.adult[i] or (tokens and not all(t in title for t in tokens)): continue
            if genre and genre not in self.genre_sets[i]: continue
            if format and self.formats[i]!=format: continue
            ranked.append((i,(3 if title==q else 2 if title.startswith(q) else 1 if q in title else 0,self.ratings[i],self.members[i])))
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
        for i in np.argsort(-score,kind="stable"):
            if self.adult[i] or int(self.df.anime_id.iat[i]) in excluded or strongest[i]<.25 or score[i]<=0: continue
            if genre and genre not in self.genre_sets[i]: continue
            if format and self.formats[i]!=format: continue
            if max_episodes is not None and (not np.isfinite(self.episodes[i]) or self.episodes[i]<=0 or self.episodes[i]>max_episodes): continue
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

    def taste(self,ids):
        from collections import Counter
        genres=Counter()
        matched=0
        for anime_id in dict.fromkeys(ids):
            i=self.by_id.get(anime_id)
            if i is None or self.adult[i]:continue
            matched+=1
            genres.update(self.genre_sets[i])
        return {"matched":matched,"genres":[{"name":g,"titles":n} for g,n in sorted(genres.items(),key=lambda p:(-p[1],p[0]))[:12]]}
