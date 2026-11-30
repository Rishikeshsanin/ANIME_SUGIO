"""CPU-only discovery and ranking. All public identities are catalog IDs."""
from pathlib import Path
import re
import unicodedata
import json
import hashlib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .engine import AnimeEngine, clean_genres, franchise_key, safe_float, safe_int

def normalize_title(value):
    text=unicodedata.normalize('NFKC',str(value)).casefold()
    return ' '.join(re.sub(r'[^\w]+',' ',text,flags=re.UNICODE).split())

class Catalog:
    def __init__(self,path:Path):
        self.path=Path(path)
        self.manifest=None
        manifest=self.path.with_suffix('.manifest.json')
        if manifest.is_file():
            self.manifest=json.loads(manifest.read_text(encoding='utf-8'))
            if self.manifest.get('derived_sha256')!=hashlib.sha256(self.path.read_bytes()).hexdigest():raise ValueError('Catalog manifest digest mismatch')
        self.engine=AnimeEngine(path)
        self.df=self.engine.df
        ids=self.df.anime_id.tolist()
        if any(i<=0 for i in ids) or len(ids)!=len(set(ids)):
            raise ValueError("Catalog identifiers must be positive and unique")
        self.by_id={int(i):n for n,i in enumerate(ids)}
        self.titles=[normalize_title(v) for v in self.df.name]
        self.search_titles=[self.titles[i]+' '+normalize_title(' '.join(self.list_field(i,'aliases'))) for i in range(len(self.df))]
        self.genre_sets=[set(clean_genres(g)) for g in self.df.genre]
        self.formats=self.df.type.to_numpy()
        self.ratings=self.df.rating.to_numpy(dtype=float)
        self.members=self.df.members.to_numpy(dtype=int)
        self.episodes=self.df.episodes_num.to_numpy(dtype=float)
        self.total_minutes=np.array([(safe_int(self.optional(i,"duration_seconds"))*self.episodes[i]/60) if safe_int(self.optional(i,"duration_seconds"))>0 and np.isfinite(self.episodes[i]) and self.episodes[i]>0 else np.nan for i in range(len(self.df))])
        self.aliases={"attack on titan":"shingeki no kyojin","demon slayer":"kimetsu no yaiba","my hero academia":"boku no hero academia"}
        self.adult=np.array([bool(set(clean_genres(g)) & {"Hentai","Erotica","Rx"}) for g in self.df.genre])
        self.years=np.array([safe_int(self.optional(i,"year")) for i in range(len(self.df))])
        self.seasons=[self.optional(i,"season") for i in range(len(self.df))]
        self.statuses=[self.optional(i,"status") for i in range(len(self.df))]
        self.release_years=sorted({int(self.years[i]) for i in range(len(self.df)) if not self.adult[i] and 1907<=self.years[i]<=2100},reverse=True)
        self.available_periods=sorted({(int(self.years[i]),self.seasons[i]) for i in range(len(self.df)) if not self.adult[i] and 1907<=self.years[i]<=2100 and self.seasons[i] in {"WINTER","SPRING","SUMMER","FALL"}},key=lambda x:(x[0],{"WINTER":0,"SPRING":1,"SUMMER":2,"FALL":3}[x[1]]),reverse=True)
    def list_field(self,i,name):
        if name not in self.df.columns:return []
        try:
            value=json.loads(self.df[name].iat[i]);return value if isinstance(value,list) else []
        except (ValueError,TypeError):return []
    def optional(self,i,name):
        if name not in self.df.columns:return None
        value=self.df[name].iat[i]
        return str(value) if str(value) else None
    def index(self,anime_id):
        if anime_id not in self.by_id: raise KeyError("Anime not found")
        return self.by_id[anime_id]
    def item(self,i):
        r=self.df.iloc[i]
        return {"id":int(r.anime_id),"title":str(r["name"]),"genres":clean_genres(r.genre),"format":str(r.type),"episodes":safe_int(r.episodes) or None,"rating":safe_float(r.rating) or None,"members":safe_int(r.members) or None,"year":safe_int(self.optional(i,"year")) or None,"season":self.optional(i,"season"),"status":self.optional(i,"status"),"studios":self.list_field(i,"studios"),"aliases":self.list_field(i,"aliases"),"related_ids":[x for x in self.list_field(i,"related_ids") if type(x) is int and x in self.by_id and not self.adult[self.by_id[x]]],"duration_seconds":safe_int(self.optional(i,"duration_seconds")) or None}
    def related(self,anime_id,limit=36):
        i=self.index(anime_id)
        if self.adult[i]:raise KeyError("Anime not found")
        ids={x for x in self.list_field(i,"related_ids") if type(x) is int and x in self.by_id and x!=anime_id and not self.adult[self.by_id[x]]}
        # The source publishes untyped related IDs, not canon or sequel edges.
        items=[self.item(self.by_id[aid]) for aid in ids]
        seasons={"WINTER":0,"SPRING":1,"SUMMER":2,"FALL":3}
        items.sort(key=lambda row:(row["year"] is None,row["year"] or 0,seasons.get(row["season"],4),normalize_title(row["title"]),row["id"]))
        return {"anchor":self.item(i),"items":items[:limit],"total":len(items),"ordering":"Known first-release year/season; relationship types and canon order are not available."}
    def search(self,q="",genre="",format="",limit=24,offset=0,year=None,season="",status="",sort="relevance",min_rating=None,max_minutes=None,studio=""):
        q=normalize_title(q)
        q=self.aliases.get(q,q)
        ranked=[]
        tokens=q.split()
        for i,title in enumerate(self.titles):
            if self.adult[i] or (tokens and not all(t in self.search_titles[i] for t in tokens)): continue
            if year is not None and self.years[i]!=year:continue
            if season and self.seasons[i]!=season:continue
            if status and self.statuses[i]!=status:continue
            if min_rating is not None and (self.ratings[i]<=0 or self.ratings[i]<min_rating):continue
            if max_minutes is not None and (not np.isfinite(self.total_minutes[i]) or self.total_minutes[i]>max_minutes):continue
            if studio and not any(normalize_title(studio) in normalize_title(x) for x in self.list_field(i,"studios") if isinstance(x,str)):continue
            if genre and genre not in self.genre_sets[i]: continue
            if format and self.formats[i]!=format: continue
            relevance=(3 if title==q else 2 if title.startswith(q) else 1 if q and q in title else 0)
            if sort=="title": key=(title,int(self.df.anime_id.iat[i]))
            elif sort=="newest": key=(-self.years[i],-{"WINTER":1,"SPRING":2,"SUMMER":3,"FALL":4}.get(self.seasons[i],0),title,int(self.df.anime_id.iat[i]))
            elif sort=="rating": key=(-self.ratings[i],title,int(self.df.anime_id.iat[i]))
            elif sort=="shortest": key=(float(self.total_minutes[i]) if np.isfinite(self.total_minutes[i]) else float("inf"),title,int(self.df.anime_id.iat[i]))
            else: key=(-relevance,-self.ratings[i],-self.members[i],-self.years[i],int(self.df.anime_id.iat[i]))
            ranked.append((i,key))
        ranked.sort(key=lambda x:x[1])
        return {"items":[self.item(i) for i,_ in ranked[offset:offset+limit]],"total":len(ranked)}
    def release_center(self,year,season,status="",limit=24,offset=0):
        from collections import Counter
        eligible=[i for i in range(len(self.df)) if not self.adult[i] and self.years[i]==year and self.seasons[i]==season]
        counts=Counter(self.statuses[i] if self.statuses[i] in {"ONGOING","UPCOMING","FINISHED"} else "UNKNOWN" for i in eligible)
        page=self.search(year=year,season=season,status=status,limit=limit,offset=offset,sort="title")
        return {**page,"year":year,"season":season,"counts":{key:counts[key] for key in ("UPCOMING","ONGOING","FINISHED","UNKNOWN")},"snapshot":self.manifest.get("release") if self.manifest else None,"disclaimer":"First-release seasons and status from the pinned snapshot, not exact episode air dates or live status."}
    def resolve_title(self,title):
        normalized=normalize_title(title)
        normalized=self.aliases.get(normalized,normalized)
        exact=[i for i,t in enumerate(self.titles) if t==normalized and not self.adult[i]]
        if not exact:
            exact=[i for i in range(len(self.df)) if not self.adult[i] and normalized in {normalize_title(a) for a in self.list_field(i,"aliases")}]
        if len(exact)!=1:
            raise ValueError("Use a unique exact title or alias: "+title[:120])
        return int(self.df.anime_id.iat[exact[0]])
    def recommend(self,seeds,exclude=(),negative=(),count=24,variety=.65,genre="",format="",max_episodes=None,exclude_genres=(),max_minutes=None):
        if not seeds: raise ValueError("Choose at least one favorite")
        indices=[self.index(i) for i in dict.fromkeys(seeds)]
        if any(self.adult[i] for i in indices): raise ValueError("Explicit catalog entries are not supported")
        matrix=self.engine.matrix
        similarity=cosine_similarity(matrix[indices],matrix)
        scores=similarity.mean(axis=0)
        strongest=similarity.max(axis=0)
        neg_idx=[self.by_id[i] for i in dict.fromkeys(negative) if i in self.by_id]
        penalty=cosine_similarity(matrix[neg_idx],matrix).max(axis=0) if neg_idx else np.zeros(len(self.df))
        score=.78*scores+.15*strongest+.07*self.engine.quality_norm-.18*penalty
        excluded=set(seeds)|set(exclude)|set(negative)
        return self._select(indices,similarity,scores,strongest,score,excluded,count,variety,genre,format,max_episodes,exclude_genres,max_minutes)

    def _select(self,indices,similarity,scores,strongest,score,excluded,count,variety,genre,format,max_episodes,exclude_genres,max_minutes):
        matrix=self.engine.matrix
        excluded_genres=set(exclude_genres)
        candidates=[]
        for i in np.argsort(-score,kind="stable"):
            if self.adult[i] or int(self.df.anime_id.iat[i]) in excluded or strongest[i]<.25 or score[i]<=0: continue
            if genre and genre not in self.genre_sets[i]: continue
            if excluded_genres&self.genre_sets[i]:continue
            if max_minutes is not None and (not np.isfinite(self.total_minutes[i]) or self.total_minutes[i]>max_minutes):continue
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

    def smart_search(self,query,exclude=()):
        parts=[p.strip() for p in query.split(";") if p.strip()]
        if not parts or not parts[0].lower().startswith("like "):raise ValueError("Start with Like <anime title>; then add supported semicolon-separated filters")
        seed=self.resolve_title(parts[0][5:].strip())
        filters={}; forbidden=[]
        genre_map={g.casefold():g for g in self.engine.genres}
        for clause in parts[1:]:
            value=clause.casefold()
            m=re.fullmatch(r"(?:under|at most) (\d{1,4}) episodes?",value)
            if m and 1<=int(m.group(1))<=2000:filters["max_episodes"]=int(m.group(1));continue
            m=re.fullmatch(r"(?:within|at most) (\d{1,5}) minutes?",value)
            if m and 1<=int(m.group(1))<=10080:filters["max_minutes"]=int(m.group(1));continue
            if value.startswith("without ") and value[8:] in genre_map:forbidden.append(genre_map[value[8:]]);continue
            if value.startswith("with ") and value[5:] in genre_map:filters["genre"]=genre_map[value[5:]];continue
            if value in {"movies","movie","tv"}:filters["format"]="Movie" if value!="tv" else "TV";continue
            raise ValueError("Unsupported filter: "+clause[:80])
        if len(forbidden)>8:raise ValueError("Choose up to 8 excluded genres")
        if filters.get("genre") in forbidden:raise ValueError("The same genre cannot be required and excluded")
        filters["exclude_genres"]=forbidden
        return {"seed":self.item(self.index(seed))["title"],"filters":filters,"items":self.recommend([seed],exclude=exclude,**filters)}

    def compare(self,a,b):
        i,j=self.index(a),self.index(b)
        result=self.engine.compare(i,j)
        similarity=result["semantic"]; overlap=result["genre_jaccard"]
        valid_rating=self.ratings[i]>0 and self.ratings[j]>0
        valid_members=self.members[i]>0 and self.members[j]>0
        weighted=[(.43,similarity),(.29,overlap),(.06,float(result["type_match"]))]
        if valid_rating:weighted.append((.12,max(0,1-result["rating_gap"]/5)))
        else:result["rating_gap"]=None
        if valid_members:
            pa,pb=np.log1p(self.members[i]),np.log1p(self.members[j]);weighted.append((.10,1-abs(pa-pb)/max(pa,pb)))
        else:result["audience_gap"]=None
        result["compatibility"]=round(100*sum(w*s for w,s in weighted)/sum(w for w,_ in weighted))
        result["relationship"]="Content comparison"
        result["relationship_copy"]="Catalog-based similarity; missing rating or audience signals are omitted rather than treated as matches."
        return result
    def discover(self,genres,count=36):
        target=set(genres); candidates=[]
        for i,gs in enumerate(self.genre_sets):
            if self.adult[i] or not target&gs:continue
            fit=len(target&gs)/max(1,len(target))
            score=fit*.65+len(target&gs)/max(1,len(gs))*.2+self.engine.quality_norm[i]*.1+self.engine.popularity_norm[i]*.05
            candidates.append((i,score))
        candidates.sort(key=lambda x:(-x[1],self.titles[x[0]]))
        seen={};out=[]
        for i,_ in candidates:
            key=franchise_key(self.titles[i]) or self.titles[i]
            if seen.get(key,0)>=2:continue
            seen[key]=seen.get(key,0)+1;out.append(self.item(i))
            if len(out)>=count:break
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
