import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sugio.service import Catalog
from sugio.group import group_recommend
from sugio import api

@pytest.fixture
def catalog(tmp_path):
    rows=[
        (1,"Alpha","Action, Comedy","TV",12,8,100,"action comedy hero adventure",1200),
        (2,"Beta","Drama, Comedy","TV",12,8,100,"drama comedy story adventure",1200),
        (3,"Shared","Action, Drama, Comedy","TV",12,8,100,"action drama comedy hero story adventure",1200),
        (4,"Action only","Action","TV",12,8,100,"action hero battle action",1200),
        (5,"Drama only","Drama","TV",12,8,100,"drama story drama",1200),
        (6,"Unknown duration","Action, Drama, Comedy","TV",12,8,100,"action drama comedy hero story adventure",None),
        (7,"Restricted","Hentai, Comedy","TV",12,8,100,"action drama comedy hero story adventure",1200),
        (8,"Quick movie","Action, Drama, Comedy","Movie",1,8,100,"action drama comedy hero story adventure",3600),
    ]
    path=tmp_path/"fixture.csv"
    pd.DataFrame(rows,columns=["anime_id","name","genre","type","episodes","rating","members","tags","duration_seconds"]).to_csv(path,index=False)
    return Catalog(path)

def test_group_fairness_and_constraints(catalog):
    result=group_recommend(catalog,[[1],[2]])
    assert result and all(x["id"] not in {1,2,7} for x in result)
    assert result==group_recommend(catalog,[[1,1],[2]])
    assert all(len(x["member_fits"])==2 for x in result)
    assert all(abs(x["group_score"]-(.65*x["weakest_fit"]+.35*x["mean_fit"]))<.0002 for x in result)
    assert all(x["weakest_fit"]>=.12 for x in result)
    assert [x["id"] for x in group_recommend(catalog,[[1],[2]],max_minutes=60)]==[8]
    assert group_recommend(catalog,[[1],[2]],max_minutes=30)==[]
    assert all(x["id"]!=3 for x in group_recommend(catalog,[[1],[2]],exclude=[3]))
    assert [x["id"] for x in result]==[x["id"] for x in group_recommend(catalog,[[2],[1]])]

def test_group_api(catalog,monkeypatch):
    monkeypatch.setattr(api,"catalog",lambda:catalog)
    client=TestClient(api.app)
    assert client.post("/api/group",json={"groups":[[1]]}).status_code==422
    assert client.post("/api/group",json={"groups":[[1],[True]]}).status_code==422
    assert client.post("/api/group",json={"groups":[[1],[999]]}).status_code==404
    assert client.post("/api/group",json={"groups":[[1],[7]]}).status_code==422
    assert client.post("/api/group",json={"groups":[[1],[2]]}).json()["items"]
