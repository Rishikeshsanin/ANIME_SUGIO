from pathlib import Path
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sugio.service import Catalog
from sugio import api

@pytest.fixture
def c(tmp_path):
    rows=[
        (1,"Hero Alpha","Action, Comedy","TV",12,8.5,10000,"hero action comedy battle"),
        (2,"Hero Beta","Action, Comedy","TV",12,8.2,1000,"hero action comedy battle"),
        (3,"Dark Hero","Action, Mystery","TV",24,8.0,1200,"hero action mystery battle"),
        (4,"Romance","Romance, Drama","Movie",1,7.5,500,"romance drama love"),
        (5,"Restricted","Hentai, Action","TV",1,7.1,300,"hero action battle"),
        (6,"Hero Gamma","Action, Comedy","TV",12,7.9,500,"hero action comedy battle"),
    ]
    path=tmp_path/"catalog.csv"
    pd.DataFrame(rows,columns=["anime_id","name","genre","type","episodes","rating","members","tags"]).to_csv(path,index=False)
    return Catalog(path)

def test_search_identity_and_restricted(c):
    assert c.search("hero")["total"]==4
    assert c.search("Restricted")["total"]==0
    with pytest.raises(KeyError):c.index(999)

def test_multi_seed_exclusions_and_determinism(c):
    r=c.recommend([1,2],exclude=[3],negative=[4])
    assert [i["id"] for i in r]==[6]
    assert r==c.recommend([1,2],exclude=[3],negative=[4])
    assert all(0<=i["relevance"]<=1 for i in r)
    assert c.recommend([1],max_episodes=1)==[]

def test_api(c,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:c)
    client=TestClient(api.app)
    assert client.get("/api/health").status_code==200
    assert client.get("/api/anime/999").status_code==404
    assert client.get("/api/anime/5").status_code==404
    assert client.post("/api/recommend",json={"seeds":[]}).status_code==422
    assert client.post("/api/recommend",json={"seeds":[1,2]}).status_code==200
    assert client.get("/api/compare?a=1&b=2").status_code==200
    assert client.get("/").status_code==200
    assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]

def test_real_catalog():
    path=Path("data/catalog.csv")
    assert path.is_file(),"Run the explicit catalog conversion first"
    c=Catalog(path)
    assert len(c.df)==12017
    for title in ["One Punch Man","Death Note","Naruto"]:
        index=c.engine.index_for_name(title); seed=c.item(index)["id"]
        r=c.recommend([seed])
        assert r and all(x["id"]!=seed for x in r)
        assert len({x["id"] for x in r})==len(r)
        assert r==c.recommend([seed])

def test_taste_and_search_normalization(c):
    assert c.search("hero-alpha")["items"][0]["id"]==1
    assert c.taste([1,1,2,5,999])=={"matched":2,"genres":[{"name":"Action","titles":2},{"name":"Comedy","titles":2}]}

def test_compare_unknown_and_request_budget(c,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:c)
    client=TestClient(api.app)
    assert client.post("/api/recommend",content=b" "*131073).status_code==413
    assert c.recommend([1],negative=[999])==c.recommend([1])
    c.ratings[0]=0;c.members[0]=0
    result=c.compare(1,2)
    assert result["rating_gap"] is None and result["audience_gap"] is None
    assert 0<=result["compatibility"]<=100

def test_smart_search(c,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:c)
    client=TestClient(api.app)
    smart=client.post("/api/smart-search",json={"query":"Like Hero Alpha; under 12 episodes; without Mystery"})
    assert smart.status_code==200 and smart.json()["seed"]=="Hero Alpha"
    assert all(x["episodes"]<=12 and "Mystery" not in x["genres"] for x in smart.json()["items"])
    assert client.post("/api/smart-search",json={"query":"Like Hero Alpha; unknown instruction"}).status_code==422
    assert c.smart_search("Like Hero Alpha; within 60 minutes")["items"]==[]

def test_related_snapshot_order_and_restricted(tmp_path,monkeypatch):
    import json
    rows=[
        (1,"Original","Action","TV",12,8,100,"action hero",2020,"SPRING",[2,3,4,5,2,1,999]),
        (2,"Earlier film","Action","Movie",1,8,100,"action hero",2019,"FALL",[]),
        (3,"Later show","Action","TV",12,8,100,"action hero",2021,"WINTER",[]),
        (4,"Restricted","Hentai","TV",12,8,100,"action hero",2018,"WINTER",[]),
        (5,"Undated","Action","TV",12,8,100,"action hero",None,"",[]),
    ]
    frame=pd.DataFrame(rows,columns=["anime_id","name","genre","type","episodes","rating","members","tags","year","season","related_ids"])
    frame["related_ids"]=frame["related_ids"].map(json.dumps)
    path=tmp_path/"relations.csv"
    frame.to_csv(path,index=False)
    cat=Catalog(path)
    monkeypatch.setattr(api,"catalog",lambda:cat)
    client=TestClient(api.app)
    data=client.get("/api/anime/1/related").json()
    assert [x["id"] for x in data["items"]]==[2,3,5] and data["total"]==3
    assert client.get("/api/anime/1/related?limit=1").json()["items"][0]["id"]==2
    assert client.get("/api/anime/4/related").status_code==404
    assert client.get("/api/anime/999/related").status_code==404

def test_release_center_and_catalog_controls(tmp_path,monkeypatch):
    rows=[
        (1,"Zebra","Action","TV",12,8.4,100,"action adventure",2026,"FALL","ONGOING",1200,'["Studio A"]'),
        (2,"Alpha","Action","Movie",1,7.5,100,"action adventure",2026,"FALL","UPCOMING",3600,'["Studio B"]'),
        (3,"Beta","Action","TV",12,0,100,"action adventure",2026,"FALL","FINISHED",None,'["Studio A"]'),
        (4,"Restricted","Hentai","TV",12,9,100,"action adventure",2026,"FALL","ONGOING",1200,'["Studio A"]'),
        (5,"Earlier","Action","TV",12,8,100,"action adventure",2025,"SPRING","FINISHED",1200,'[]'),
    ]
    path=tmp_path/"release.csv"
    pd.DataFrame(rows,columns=["anime_id","name","genre","type","episodes","rating","members","tags","year","season","status","duration_seconds","studios"]).to_csv(path,index=False)
    cat=Catalog(path)
    monkeypatch.setattr(api,"catalog",lambda:cat)
    client=TestClient(api.app)
    data=client.get("/api/releases?year=2026&season=FALL").json()
    assert [x["id"] for x in data["items"]]==[2,3,1]
    assert data["counts"]=={"UPCOMING":1,"ONGOING":1,"FINISHED":1,"UNKNOWN":0}
    assert client.get("/api/releases?year=2026&season=FALL&status=UPCOMING").json()["total"]==1
    assert client.get("/api/releases?year=2026&season=INVALID").status_code==422
    assert [x["id"] for x in client.get("/api/catalog?min_rating=8&year=2026").json()["items"]]==[1]
    assert [x["id"] for x in client.get("/api/catalog?max_minutes=90").json()["items"]]==[2]
    assert {x["id"] for x in client.get("/api/catalog?studio=Studio%20A").json()["items"]}=={1,3}
    assert client.get("/api/catalog?sort=shortest").json()["items"][0]["id"]==2
    assert client.get("/api/catalog?sort=invalid").status_code==422
    assert client.get("/api/options").json()["release_years"]==[2026,2025]
