from functools import lru_cache
from contextlib import asynccontextmanager
import logging
import time
from starlette.concurrency import run_in_threadpool
from pathlib import Path
import os
from threading import BoundedSemaphore, Lock
from fastapi.responses import JSONResponse
from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from .accounts import router as account_router
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from typing import Annotated, Literal
from pydantic import BaseModel, Field, StrictInt
from .group import group_recommend
from .service import Catalog
from .engine import VIBES

ROOT=Path(__file__).resolve().parents[1]
PRODUCTION=os.environ.get("SUGIO_ENV")=="production"
@asynccontextmanager
async def lifespan(app):
    if PRODUCTION:
        start=time.monotonic()
        c=await run_in_threadpool(catalog)
        logging.getLogger("uvicorn.error").info("Catalog ready: %d titles in %.2fs",len(c.df),time.monotonic()-start)
    yield

app=FastAPI(lifespan=lifespan,title="ANIME SUGIO",version="2.0.0-dev",docs_url=None if PRODUCTION else "/docs",redoc_url=None if PRODUCTION else "/redoc",openapi_url=None if PRODUCTION else "/openapi.json")
app.include_router(account_router)

@app.exception_handler(RequestValidationError)
async def redact_account_validation(request,exc):
    if request.url.path.startswith("/api/account/"):
        return JSONResponse({"detail":"Invalid account request"},status_code=422)
    return await request_validation_exception_handler(request,exc)

@app.middleware("http")
async def security_headers(request,call_next):
    if request.method=="POST" and request.url.path.startswith("/api/"):
        length=request.headers.get("content-length")
        if length is None or not length.isdecimal():return JSONResponse({"detail":"Content-Length required"},status_code=411)
        limit=2_100_000 if request.url.path=="/api/account/library" else 131072
        if int(length)>limit:return JSONResponse({"detail":"Request body too large"},status_code=413)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    elif request.url.path in {"/","/static/app.js","/static/style.css","/sw.js"}:
        response.headers["Cache-Control"]="no-cache"
    return response
CATALOG_INIT=Lock()
@lru_cache(maxsize=1)
def _catalog_cached():
    default=ROOT/"data/catalog-current.csv"
    if not default.is_file():default=ROOT/"data/catalog.csv"
    path=Path(os.environ.get("SUGIO_CATALOG",str(default)))
    if not path.is_file():raise HTTPException(503,"Catalog not prepared. See README.")
    c=Catalog(path)
    if os.environ.get("SUGIO_ENV")=="production" and (not c.manifest or c.manifest.get("license")!="ODbL-1.0 + DbCL-1.0"):
        raise HTTPException(503,"Production mode requires the separate attributed open catalog")
    return c

def catalog():
    # Single cold model initialization even with concurrent first requests.
    with CATALOG_INIT:
        return _catalog_cached()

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
    exclude_genres:list[str]=Field(default_factory=list,max_length=8)
    max_minutes:int|None=Field(default=None,ge=1,le=10080)

class SmartRequest(BaseModel):
    query:str=Field(min_length=5,max_length=300)
    exclude:list[int]=Field(default_factory=list,max_length=5000)

@app.get("/api/health")
def health():
    c=catalog()
    return {"status":"ready","titles":len(c.df),"snapshot":c.manifest.get("release") if c.manifest else "legacy; freshness and license unverified","source":c.manifest.get("source") if c.manifest else "legacy user-supplied snapshot","license":c.manifest.get("license") if c.manifest else None,"has_seasons":"year" in c.df.columns}

@app.get("/api/catalog")
def search(q:str=Query("",max_length=120),genre:str=Query("",max_length=80),format:str=Query("",max_length=30),limit:int=Query(24,ge=1,le=60),offset:int=Query(0,ge=0,le=100000),year:int|None=Query(None,ge=1907,le=2100),season:str=Query("",max_length=10),status:str=Query("",max_length=10),sort:Literal["relevance","title","newest","rating","shortest"]="relevance",min_rating:float|None=Query(None,ge=0,le=10),max_minutes:int|None=Query(None,ge=1,le=10080),studio:str=Query("",max_length=100)):
    return catalog().search(q,genre,format,limit,offset,year,season,status,sort,min_rating,max_minutes,studio)

@app.get("/api/releases")
def release_center(year:int=Query(...,ge=1907,le=2100),season:Literal["WINTER","SPRING","SUMMER","FALL"]="WINTER",status:Literal["","UPCOMING","ONGOING","FINISHED"]="",limit:int=Query(24,ge=1,le=60),offset:int=Query(0,ge=0,le=100000)):
    return catalog().release_center(year,season,status,limit,offset)

@app.get("/api/catalog-license")
def catalog_license():
    return FileResponse(ROOT/"data/OPEN_DATABASE_LICENSE.txt",media_type="text/plain")

@app.get("/api/catalog-manifest")
def catalog_manifest():
    c=catalog()
    if not c.manifest:raise HTTPException(404,"Legacy catalog has no verified manifest")
    return c.manifest

@app.get("/api/catalog-download")
def catalog_download():
    c=catalog()
    if not c.manifest or c.manifest.get("license")!="ODbL-1.0 + DbCL-1.0":raise HTTPException(404,"Only the separately licensed catalog is available for redistribution")
    return FileResponse(c.path,media_type="text/csv",filename="sugio-open-catalog.csv")

def catalog_options(c):
    return {"release_years":c.release_years,"release_periods":[{"year":y,"season":s} for y,s in c.available_periods],"has_ratings":bool((c.ratings>0).any()),"has_durations":bool((c.total_minutes>0).any()),"genres":[g for g in c.engine.genres if g not in {"Hentai","Erotica","Rx"}],"formats":c.engine.types,"vibes":[{"name":k,"genres":v["genres"],"description":v["copy"]} for k,v in VIBES.items()]}

@app.get("/api/options")
def options():
    return catalog_options(catalog())

@app.get("/api/bootstrap")
def bootstrap():
    c=catalog()
    return {"health":health(),"options":catalog_options(c),"page":c.search(limit=24)}

@app.get("/api/anime/{anime_id}")
def detail(anime_id:int):
    c=catalog()
    try:i=c.index(anime_id)
    except KeyError:raise HTTPException(404,"Anime not found")
    if c.adult[i]:raise HTTPException(404,"Anime not found")
    return c.item(i)

@app.get("/api/anime/{anime_id}/related")
def related(anime_id:int,limit:int=Query(36,ge=1,le=60)):
    try:return catalog().related(anime_id,limit)
    except KeyError:raise HTTPException(404,"Anime not found")

RANKING_SLOTS=BoundedSemaphore(1 if PRODUCTION else 2)

@app.post("/api/recommend")
def recommend(body:Recommendation):
    if not RANKING_SLOTS.acquire(blocking=False):raise HTTPException(429,"Recommendation service busy; retry shortly")
    try:return {"items":catalog().recommend(**body.model_dump())}
    except KeyError:raise HTTPException(404,"Unknown favorite title")
    except ValueError as e:raise HTTPException(422,str(e))
    finally:RANKING_SLOTS.release()

@app.post("/api/smart-search")
def smart_search(body:SmartRequest):
    if not RANKING_SLOTS.acquire(blocking=False):raise HTTPException(429,"Recommendation service busy")
    try:return catalog().smart_search(body.query,body.exclude)
    except ValueError as e:raise HTTPException(422,str(e))
    finally:RANKING_SLOTS.release()

GroupID=Annotated[StrictInt,Field(gt=0,le=9007199254740991)]
GroupSeeds=Annotated[list[GroupID],Field(min_length=1,max_length=5)]

class GroupRequest(BaseModel):
    groups:list[GroupSeeds]=Field(min_length=2,max_length=4)
    exclude:list[GroupID]=Field(default_factory=list,max_length=5000)
    count:int=Field(default=12,ge=1,le=24)
    max_episodes:int|None=Field(default=None,ge=1,le=2000)
    max_minutes:int|None=Field(default=None,ge=15,le=10080)
    variety:float=Field(default=.65,ge=0,le=1)

@app.post("/api/group")
def group(body:GroupRequest):
    if not RANKING_SLOTS.acquire(blocking=False):raise HTTPException(429,"Recommendation service busy; retry shortly")
    try:return {"items":group_recommend(catalog(),**body.model_dump()),"method":"65% weakest member fit + 35% mean fit, diversity reranking; not a liking probability"}
    except KeyError:raise HTTPException(404,"Unknown favorite title")
    except ValueError as e:raise HTTPException(422,str(e))
    finally:RANKING_SLOTS.release()

@app.post("/api/taste")
def taste(body:TasteRequest):
    return catalog().taste(body.ids)

@app.get("/api/compare")
def compare(a:int,b:int):
    c=catalog()
    try:i,j=c.index(a),c.index(b)
    except KeyError:raise HTTPException(404,"Anime not found")
    if c.adult[i] or c.adult[j]:raise HTTPException(404,"Anime not found")
    return {"a":c.item(i),"b":c.item(j),**c.compare(a,b)}

@app.get("/api/discover")
def discover(vibe:str=Query(...,max_length=80)):
    if vibe not in VIBES:raise HTTPException(404,"Unknown mood")
    c=catalog()
    return {"items":c.discover(VIBES[vibe]["genres"])}

app.mount("/static",StaticFiles(directory=ROOT/"web"),name="static")
@app.get("/sw.js",include_in_schema=False)
def service_worker():
    return FileResponse(ROOT/"web/sw.js",media_type="application/javascript",headers={"Cache-Control":"no-cache","Service-Worker-Allowed":"/"})
@app.api_route("/",methods=["GET","HEAD"])
def home():
    return FileResponse(ROOT/"web/index.html",headers={"Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})
