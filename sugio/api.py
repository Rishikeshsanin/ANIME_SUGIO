from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .service import Catalog
from .engine import VIBES

ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title="ANIME SUGIO",version="2.0.0-dev")

@app.middleware("http")
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    return response
@lru_cache(maxsize=1)
def catalog():
    path=ROOT/"data/catalog.csv"
    if not path.is_file():raise HTTPException(503,"Catalog not prepared. See README.")
    return Catalog(path)

class TasteRequest(BaseModel):
    ids:list[int]=Field(default_factory=list,max_length=5000)

class Recommendation(BaseModel):
    seeds:list[int]=Field(min_length=1,max_length=12)
    exclude:list[int]=Field(default_factory=list,max_length=5000)
    negative:list[int]=Field(default_factory=list,max_length=100)
    count:int=Field(default=24,ge=1,le=36)
    variety:float=Field(default=.65,ge=0,le=1)
    genre:str=Field(default="",max_length=80)
    format:str=Field(default="",max_length=30)
    max_episodes:int|None=Field(default=None,ge=1,le=2000)

@app.get("/api/health")
def health():
    c=catalog()
    return {"status":"ready","titles":len(c.df),"snapshot":"legacy; freshness and license unverified"}

@app.get("/api/catalog")
def search(q:str=Query("",max_length=120),genre:str=Query("",max_length=80),format:str=Query("",max_length=30),limit:int=Query(24,ge=1,le=60),offset:int=Query(0,ge=0,le=12000)):
    return catalog().search(q,genre,format,limit,offset)

@app.get("/api/options")
def options():
    c=catalog()
    return {"genres":[g for g in c.engine.genres if g not in {"Hentai","Erotica","Rx"}],"formats":c.engine.types,"vibes":[{"name":k,"genres":v["genres"],"description":v["copy"]} for k,v in VIBES.items()]}

@app.get("/api/anime/{anime_id}")
def detail(anime_id:int):
    c=catalog()
    try:i=c.index(anime_id)
    except KeyError:raise HTTPException(404,"Anime not found")
    if c.adult[i]:raise HTTPException(404,"Anime not found")
    return c.item(i)

@app.post("/api/recommend")
def recommend(body:Recommendation):
    try:return {"items":catalog().recommend(**body.model_dump())}
    except KeyError:raise HTTPException(404,"Unknown favorite or feedback title")
    except ValueError as e:raise HTTPException(422,str(e))

@app.post("/api/taste")
def taste(body:TasteRequest):
    return catalog().taste(body.ids)

@app.get("/api/compare")
def compare(a:int,b:int):
    c=catalog()
    try:i,j=c.index(a),c.index(b)
    except KeyError:raise HTTPException(404,"Anime not found")
    if c.adult[i] or c.adult[j]:raise HTTPException(404,"Anime not found")
    return {"a":c.item(i),"b":c.item(j),**c.engine.compare(i,j)}

@app.get("/api/discover")
def discover(vibe:str=Query(...,max_length=80)):
    if vibe not in VIBES:raise HTTPException(404,"Unknown mood")
    c=catalog()
    ids=c.engine.discover(VIBES[vibe]["genres"],count=60)
    return {"items":[c.item(i) for i in ids if not c.adult[i]][:36]}

app.mount("/static",StaticFiles(directory=ROOT/"web"),name="static")
@app.get("/")
def home():
    return FileResponse(ROOT/"web/index.html",headers={"Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})
