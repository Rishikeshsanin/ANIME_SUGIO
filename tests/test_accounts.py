from fastapi.testclient import TestClient
from sugio.api import app
from sugio.accounts import ATTEMPTS

URL="http://127.0.0.1:8002"
PASSWORD="test-only-long-password"
ENTRY={"id":1,"title":"Cowboy Bebop","status":"watching","progress":3,"favorite":True,"rating":9}
def client():
    return TestClient(app,base_url=URL,client=("127.0.0.1",45000),headers={"Origin":URL})

def test_local_account_isolation_and_revocation(tmp_path,monkeypatch):
    monkeypatch.setenv("SUGIO_LOCAL_ACCOUNTS","1")
    monkeypatch.setenv("SUGIO_ACCOUNT_DB",str(tmp_path/"account.sqlite3"))
    ATTEMPTS.clear()
    a,b=client(),client()
    assert a.get("/api/account/session").json()=={"enabled":True,"username":None}
    bad=a.post("/api/account/register",json={"username":"alice","password":PASSWORD},headers={"Origin":"https://other.example"})
    assert bad.status_code==403
    login=a.post("/api/account/register",json={"username":"alice","password":PASSWORD})
    assert login.status_code==200 and "HttpOnly" in login.headers["set-cookie"] and "SameSite=strict" in login.headers["set-cookie"]
    alice=login.json()["account_id"]
    assert a.post("/api/account/library",json={"account_id":alice,"revision":0,"items":[ENTRY]}).json()=={"revision":1}
    assert a.post("/api/account/library",json={"account_id":alice,"revision":0,"items":[]}).status_code==409
    bob_response=b.post("/api/account/register",json={"username":"bob","password":PASSWORD}).json()
    assert bob_response["items"]==[]
    bob=bob_response["account_id"]
    assert b.get("/api/account/session").json()["items"]==[]
    assert b.post("/api/account/library",json={"account_id":alice,"revision":0,"items":[ENTRY]}).status_code==409
    assert b.post("/api/account/logout",json={"account_id":alice}).status_code==409
    assert b.post("/api/account/delete",json={"account_id":alice,"password":PASSWORD}).status_code==409
    assert b.post("/api/account/library",json={"account_id":bob,"revision":0,"items":[{**ENTRY,"progress":8}]}).status_code==200
    assert a.get("/api/account/session").json()["items"][0]["progress"]==3
    old=a.cookies.get("sugio_local_session")
    assert a.post("/api/account/logout",json={"account_id":alice}).status_code==200
    assert a.get("/api/account/session").json()["username"] is None
    a.cookies.set("sugio_local_session",old,path="/api/account")
    assert a.post("/api/account/library",json={"account_id":alice,"revision":1,"items":[]}).status_code==401
    a.cookies.clear()
    assert a.post("/api/account/login",json={"username":"alice","password":"incorrect-long-password"}).status_code==401
    assert a.post("/api/account/login",json={"username":"alice","password":PASSWORD}).json()["items"][0]["progress"]==3
    assert a.post("/api/account/delete",json={"account_id":alice,"password":PASSWORD}).status_code==200
    assert a.get("/api/account/session").json()["username"] is None
    assert b.get("/api/account/session").json()["items"][0]["progress"]==8
    assert PASSWORD.encode() not in (tmp_path/"account.sqlite3").read_bytes()
    monkeypatch.setenv("SUGIO_ENV","production")
    assert b.get("/api/account/session").json()=={"enabled":False}
    assert b.post("/api/account/login",json={"username":"bob","password":PASSWORD}).status_code==404

def test_invalid_account_input_redacted(tmp_path,monkeypatch):
    monkeypatch.setenv("SUGIO_LOCAL_ACCOUNTS","1")
    monkeypatch.setenv("SUGIO_ACCOUNT_DB",str(tmp_path/"account.sqlite3"))
    r=client().post("/api/account/register",json={"username":"alice","password":{"secret":"do-not-echo"}})
    assert r.status_code==422 and "do-not-echo" not in r.text
