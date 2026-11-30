"""Optional single-machine accounts. Deliberately unavailable in public/production mode."""
from collections import deque
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from threading import Lock, BoundedSemaphore
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, ConfigDict, model_validator

router=APIRouter(prefix="/api/account",tags=["local accounts"])
COOKIE="sugio_local_session"
TTL=7*24*3600
HASH_SLOTS=BoundedSemaphore(2)
ATTEMPT_LOCK=Lock()
ATTEMPTS=deque()
ROOT=Path(__file__).resolve().parents[1]

def enabled():
    return os.getenv("SUGIO_LOCAL_ACCOUNTS")=="1" and os.getenv("SUGIO_ENV")!="production"

def local_request(request:Request,write=False):
    if not enabled():raise HTTPException(404,"Local accounts disabled")
    try:loopback=ipaddress.ip_address(request.client.host).is_loopback
    except (ValueError,AttributeError):loopback=False
    if not loopback or request.url.hostname not in {"127.0.0.1","localhost","::1"}:
        raise HTTPException(403,"Local accounts require loopback")
    if write and request.headers.get("origin")!=f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(403,"Same-origin request required")

def rate_limit():
    with ATTEMPT_LOCK:
        now=time.monotonic()
        while ATTEMPTS and ATTEMPTS[0]<now-60:ATTEMPTS.popleft()
        if len(ATTEMPTS)>=12:raise HTTPException(429,"Too many authentication attempts; retry later")
        ATTEMPTS.append(now)

def derive(password,salt):
    if not HASH_SLOTS.acquire(blocking=False):raise HTTPException(429,"Authentication busy")
    try:
        return hashlib.scrypt(password.encode("utf-8"),salt=salt,n=2**17,r=8,p=1,dklen=32,maxmem=256*1024*1024)
    finally:HASH_SLOTS.release()

def digest(token):
    return hashlib.sha256(token.encode("ascii")).digest()

class Credentials(BaseModel):
    model_config=ConfigDict(extra="forbid")
    username:str=Field(max_length=64)
    password:SecretStr

class AccountIdentity(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    account_id:int=Field(ge=1,le=9007199254740991)

class Password(AccountIdentity):
    password:SecretStr

class Entry(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    id:int=Field(ge=1,le=9007199254740991)
    title:str=Field(min_length=1,max_length=500)
    status:Literal["plan","watching","completed","on_hold","dropped","dismissed"]
    progress:int=Field(ge=0,le=2000)
    favorite:bool=False
    rating:int|None=Field(default=None,ge=1,le=10)

class Library(AccountIdentity):
    model_config=ConfigDict(extra="forbid",strict=True)
    revision:int=Field(ge=0,le=9007199254740991)
    items:list[Entry]=Field(max_length=5000)
    @model_validator(mode="after")
    def unique(self):
        if len({x.id for x in self.items})!=len(self.items):raise ValueError("Duplicate title identifiers")
        return self

def username_of(value):
    name=value.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,31}",name):raise HTTPException(422,"Use 3–32 letters, numbers, underscores or hyphens")
    return name

def password_of(value):
    p=value.get_secret_value()
    if not 12<=len(p)<=128:raise HTTPException(422,"Use a password of 12–128 characters")
    return p

class AccountStore:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if not self.path.exists():
            try:
                fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
            except FileExistsError:pass
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS accounts(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
                  salt BLOB NOT NULL, password_hash BLOB NOT NULL,
                  profile TEXT NOT NULL DEFAULT '[]', revision INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sessions(
                  token_hash BLOB PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                  expires INTEGER NOT NULL);
                CREATE INDEX IF NOT EXISTS sessions_account ON sessions(account_id);
            """)
    @contextmanager
    def connection(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:yield db
        finally:db.close()
    def register(self,name,password):
        salt=secrets.token_bytes(16);hashed=derive(password,salt)
        try:
            with self.connection() as db:
                result=db.execute("INSERT INTO accounts(username,salt,password_hash) VALUES(?,?,?)",(name,salt,hashed))
                return result.lastrowid
        except sqlite3.IntegrityError:raise HTTPException(409,"Username unavailable")
    def authenticate(self,name,password):
        with self.connection() as db:
            row=db.execute("SELECT id,salt,password_hash FROM accounts WHERE username=?",(name,)).fetchone()
        supplied=derive(password,row["salt"] if row else b"\0"*16)
        if not hmac.compare_digest(supplied,row["password_hash"] if row else b"\0"*32) or row is None:
            raise HTTPException(401,"Invalid username or password")
        return row["id"]
    def session(self,account_id):
        token=secrets.token_urlsafe(32);now=int(time.time())
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE expires<=?",(now,))
            db.execute("DELETE FROM sessions WHERE account_id=? AND token_hash NOT IN (SELECT token_hash FROM sessions WHERE account_id=? ORDER BY expires DESC LIMIT 4)",(account_id,account_id))
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),account_id,now+TTL))
        return token
    def lookup(self,db,token):
        return db.execute("SELECT a.* FROM accounts a JOIN sessions s ON a.id=s.account_id WHERE s.token_hash=? AND s.expires>?",(digest(token),int(time.time()))).fetchone()
    def view(self,token):
        with self.connection() as db:row=self.lookup(db,token)
        if row is None:raise HTTPException(401,"Sign in to a local account")
        return {"enabled":True,"account_id":row["id"],"username":row["username"],"revision":row["revision"],"items":json.loads(row["profile"])}
    def save(self,token,body):
        payload=json.dumps([x.model_dump() for x in body.items],ensure_ascii=False,separators=(",",":"))
        if len(payload.encode("utf-8"))>2_000_000:raise HTTPException(413,"Library too large")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row=self.lookup(db,token)
            if row is None:raise HTTPException(401,"Sign in to a local account")
            if row["id"]!=body.account_id:raise HTTPException(409,"Account changed in another tab; export unsaved changes and reload.")
            if row["revision"]!=body.revision:raise HTTPException(409,"Library changed in another tab. Reload or export before retrying.")
            db.execute("UPDATE accounts SET profile=?,revision=revision+1 WHERE id=?",(payload,row["id"]))
            return {"revision":row["revision"]+1}
    def logout(self,token):
        with self.connection() as db:db.execute("DELETE FROM sessions WHERE token_hash=?",(digest(token),))
    def delete(self,token,password,account_id):
        with self.connection() as db:row=self.lookup(db,token)
        if row is None:raise HTTPException(401,"Sign in to a local account")
        if row["id"]!=account_id:raise HTTPException(409,"Account changed in another tab")
        if not hmac.compare_digest(derive(password,row["salt"]),row["password_hash"]):raise HTTPException(401,"Invalid password")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current=self.lookup(db,token)
            if current is None or current["id"]!=account_id:raise HTTPException(401,"Session changed")
            db.execute("DELETE FROM accounts WHERE id=?",(current["id"],))

@lru_cache(maxsize=4)
def get_store(path):return AccountStore(path)

def store():return get_store(os.getenv("SUGIO_ACCOUNT_DB",str(ROOT/"data/private/accounts.sqlite3")))

def token_of(request):
    token=request.cookies.get(COOKIE,"")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}",token):raise HTTPException(401,"Sign in to a local account")
    return token

def signed_in(request,response,token):
    old=request.cookies.get(COOKIE,"")
    if re.fullmatch(r"[A-Za-z0-9_-]{43}",old) and old!=token:store().logout(old)
    response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite="strict",path="/api/account",secure=False)
    return store().view(token)

@router.get("/session")
def session_status(request:Request):
    if not enabled():return {"enabled":False}
    local_request(request)
    try:return store().view(token_of(request))
    except HTTPException as e:
        if e.status_code!=401:raise
        return {"enabled":True,"username":None}

@router.post("/register")
def register(body:Credentials,request:Request,response:Response):
    local_request(request,True);rate_limit()
    aid=store().register(username_of(body.username),password_of(body.password))
    return signed_in(request,response,store().session(aid))

@router.post("/login")
def login(body:Credentials,request:Request,response:Response):
    local_request(request,True);rate_limit()
    aid=store().authenticate(username_of(body.username),password_of(body.password))
    return signed_in(request,response,store().session(aid))

@router.post("/library")
def save_library(body:Library,request:Request):
    local_request(request,True)
    return store().save(token_of(request),body)

@router.post("/logout")
def logout(body:AccountIdentity,request:Request,response:Response):
    local_request(request,True);token=token_of(request)
    if store().view(token)["account_id"]!=body.account_id:raise HTTPException(409,"Account changed in another tab")
    store().logout(token)
    response.delete_cookie(COOKIE,path="/api/account",httponly=True,samesite="strict")
    return {"signed_out":True}

@router.post("/delete")
def delete_account(body:Password,request:Request,response:Response):
    local_request(request,True);rate_limit()
    store().delete(token_of(request),password_of(body.password),body.account_id)
    response.delete_cookie(COOKIE,path="/api/account",httponly=True,samesite="strict")
    return {"deleted":True}
