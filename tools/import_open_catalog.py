"""Import a pinned, independently licensed public release without scraping providers.
Only factual catalog metadata and source IDs are retained; images are not downloaded.
Derived CSV remains ODbL/DbCL. Do not merge with the unlicensed legacy snapshot.
"""
import csv
import hashlib
import json
import re
import tempfile
import urllib.request
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
URL="https://github.com/cedya77/anime-offline-database/releases/download/2026-47/anime-offline-database.jsonl"
SHA256="0a0ae3888f125cc32640480624e1d13611491cb0a0a76bb7925a7e3f310c1d85"
SIZE=61367063
RELEASE="2026-47"
FIELDS=["anime_id","name","genre","type","episodes","rating","members","tags","aliases","year","season","status","studios","related_ids","duration_seconds"]
GENRES={g.casefold():g for g in ["Action","Adventure","Cars","Comedy","Dementia","Demons","Drama","Ecchi","Fantasy","Game","Harem","Historical","Horror","Josei","Kids","Magic","Martial Arts","Mecha","Military","Music","Mystery","Parody","Police","Psychological","Romance","Samurai","School","Sci-Fi","Seinen","Shoujo","Shoujo Ai","Shounen","Shounen Ai","Slice of Life","Space","Sports","Super Power","Supernatural","Thriller","Vampire","Hentai","Yaoi","Yuri"]}
GENRES.update({"science fiction":"Sci-Fi","sci fi":"Sci-Fi","slice-of-life":"Slice of Life","super powers":"Super Power","erotica":"Hentai","pornography":"Hentai","explicit sex":"Hentai","adult animation":"Hentai","sexual content":"Hentai"})
MAL=re.compile(r"^https://myanimelist\.net/anime/([1-9]\d{0,8})(?:/[^?#]*)?$")

def mal_ids(values):
    return sorted({int(m.group(1)) for v in values if isinstance(v,str) and (m:=MAL.fullmatch(v))})

def texts(value,max_items=300):
    if not isinstance(value,list):return []
    return list(dict.fromkeys(x.strip()[:300] for x in value[:max_items] if isinstance(x,str) and x.strip()))

def bounded_int(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or int(v)!=v:return None
    return int(v)

def convert(source:Path,target:Path):
    stats=Counter();seen=set();target.parent.mkdir(parents=True,exist_ok=True)
    temp=target.with_suffix(".tmp")
    try:
        with source.open("r",encoding="utf-8") as stream,temp.open("w",encoding="utf-8",newline="") as out:
            meta=json.loads(next(stream))
            if not isinstance(meta,dict) or "sources" in meta:raise ValueError("Expected JSONL metadata header")
            writer=csv.DictWriter(out,fieldnames=FIELDS);writer.writeheader()
            for line in stream:
                stats["source_rows"]+=1
                if len(line)>2_000_000:raise ValueError("Oversized metadata row")
                row=json.loads(line)
                if not isinstance(row,dict):raise ValueError("Invalid metadata row")
                ids=mal_ids(row.get("sources") or [])
                if len(ids)!=1:stats["missing_or_ambiguous_mal_id"]+=1;continue
                aid=ids[0]
                if aid in seen:raise ValueError(f"Duplicate MAL identity {aid}")
                title=row.get("title")
                if not isinstance(title,str) or not title.strip() or len(title)>500:stats["invalid_title"]+=1;continue
                seen.add(aid)
                tags=texts(row.get("tags"))
                normalized={GENRES[t.casefold()] for t in tags if t.casefold() in GENRES}
                if any("hentai" in t.casefold() or "pornograph" in t.casefold() for t in tags):normalized.add("Hentai")
                season=row.get("animeSeason") or {}
                duration=row.get("duration") or {}
                status=row.get("status")
                fmt={"TV":"TV","MOVIE":"Movie","OVA":"OVA","ONA":"ONA","SPECIAL":"Special"}.get(row.get("type"),"Unknown")
                writer.writerow({"anime_id":aid,"name":title,"genre":", ".join(sorted(normalized)),"type":fmt,
                    "episodes":bounded_int(row.get("episodes"),1,20000) or "",
                    "rating":"","members":"","tags":" ".join(tags),
                    "aliases":json.dumps(texts(row.get("synonyms")),ensure_ascii=False),
                    "year":bounded_int(season.get("year"),1907,2100) or "",
                    "season":season.get("season") if season.get("season") in {"WINTER","SPRING","SUMMER","FALL"} else "",
                    "status":status if status in {"FINISHED","ONGOING","UPCOMING"} else "UNKNOWN",
                    "studios":json.dumps(texts(row.get("studios"),50),ensure_ascii=False),
                    "related_ids":json.dumps(mal_ids(row.get("relatedAnime") or [])),
                    "duration_seconds":bounded_int(duration.get("value"),1,86400) or ""})
                stats["imported"]+=1
        if stats["imported"]<10000:raise ValueError("Catalog unexpectedly small")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return dict(stats)

def main():
    with tempfile.TemporaryDirectory() as directory:
        raw=Path(directory)/"source.jsonl"
        digest=hashlib.sha256();total=0
        request=urllib.request.Request(URL,headers={"User-Agent":"AnimeSugioSnapshotImporter/2.0"})
        with urllib.request.urlopen(request,timeout=60) as response,raw.open("wb") as out:
            while chunk:=response.read(1024*1024):
                total+=len(chunk)
                if total>SIZE:raise ValueError("Release exceeds pinned size")
                digest.update(chunk);out.write(chunk)
        if total!=SIZE or digest.hexdigest()!=SHA256:raise ValueError("Release digest or size mismatch")
        target=ROOT/"data/catalog-current.csv"
        stats=convert(raw,target)
        manifest={"source":"cedya77/anime-offline-database; derived from manami-project/anime-offline-database","release":RELEASE,
            "source_url":URL,"source_sha256":SHA256,"license":"ODbL-1.0 + DbCL-1.0","derived_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
            "stats":stats,"limitations":"MAL-ID subset only; no ratings, audience, artwork or exact episode schedules"}
        target.with_suffix(".manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        print(json.dumps(manifest,indent=2))
if __name__=="__main__":
    main()
