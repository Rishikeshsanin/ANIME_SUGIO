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

def test_smart_and_group(c,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:c)
    client=TestClient(api.app)
    smart=client.post("/api/smart-search",json={"query":"Like Hero Alpha; under 12 episodes; without Mystery"})
    assert smart.status_code==200 and smart.json()["seed"]=="Hero Alpha"
    assert all(x["episodes"]<=12 and "Mystery" not in x["genres"] for x in smart.json()["items"])
    assert client.post("/api/smart-search",json={"query":"Like Hero Alpha; unknown instruction"}).status_code==422
    assert c.smart_search("Like Hero Alpha; within 60 minutes")["items"]==[]
    group=client.post("/api/group-recommend",json={"groups":[["Hero Alpha"],["Hero Beta"]]})
    assert group.status_code==200 and group.json()["items"]
    for x in group.json()["items"]:
        assert x["id"] not in (1,2) and len(x["viewer_affinity"])==2
        assert x["minimum_affinity"]==min(x["viewer_affinity"])
    assert client.post("/api/group-recommend",json={"groups":[["Unknown"],["Hero Beta"]]}).status_code==422

def test_group_catalog_id_selection_and_equity(c,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:c)
    client=TestClient(api.app)
    a=client.post("/api/group-recommend",json={"groups":[[1],[2]]})
    b=client.post("/api/group-recommend",json={"groups":[["Hero Alpha"],["Hero Beta"]]})
    assert a.status_code==200 and a.json()==b.json()
    assert a.json()["items"]
    for item in a.json()["items"]:
        assert item["id"] not in {1,2,5}
        assert item["minimum_affinity"]>=.12
    assert client.post("/api/group-recommend",json={"groups":[[1],[True]]}).status_code==422
    assert client.post("/api/group-recommend",json={"groups":[[1],[999]]}).status_code==422
    assert client.post("/api/group-recommend",json={"groups":[[1],[5]]}).status_code==422
    assert client.post("/api/group-recommend",json={"groups":[[1],[2]],"max_minutes":60}).json()["items"]==[]
    reverse=client.post("/api/group-recommend",json={"groups":[[2],[1]]}).json()["items"]
    assert [x["id"] for x in a.json()["items"]]==[x["id"] for x in reverse]
