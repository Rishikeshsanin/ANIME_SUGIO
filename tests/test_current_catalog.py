from pathlib import Path
from sugio.service import Catalog

def test_current_catalog():
    path=Path("data/catalog-current.csv")
    assert path.is_file(),"Run tools/import_open_catalog.py first"
    c=Catalog(path)
    assert len(c.df)>10000
    assert c.manifest["license"]=="ODbL-1.0 + DbCL-1.0"
    assert c.manifest["release"]=="2026-47"
    assert not any(c.df.rating) and not any(c.df.members)
    a=c.item(c.index(1))
    assert a["title"] and a["year"] and a["rating"] is None and a["members"] is None
    assert c.search("Cowboy Bebop")["total"]>0
    assert c.search(year=2026)["total"]>0
    assert all(x["year"]==2026 for x in c.search(year=2026)["items"])
    assert c.discover(["Action"])
    r=c.recommend([1])
    assert r and all(x["id"]!=1 for x in r)

    assert c.compare(1,r[0]["id"])["rating_gap"] is None
    assert c.compare(1,r[0]["id"])["audience_gap"] is None

    smart=c.smart_search("Like Cowboy Bebop; under 30 episodes; without Romance")
    assert smart["items"] and all(x["episodes"]<=30 and "Romance" not in x["genres"] for x in smart["items"])
    from sugio.group import group_recommend
    # Same favorite across two people must produce real, non-seed shared picks.
    cowboy=c.resolve_title("Cowboy Bebop")
    group=group_recommend(c,[[cowboy],[cowboy]])
    assert group and all(len(x["member_fits"])==2 and x["id"]!=cowboy for x in group)
    assert all(x["weakest_fit"]>=.12 and x["mean_fit"]>=.25 for x in group)
    # This pinned snapshot has no common candidates above the stricter floor for
    # this specific pair. An honest empty result is required, not padded picks.
    assert group_recommend(c,[[cowboy],[c.resolve_title("Samurai Champloo")]])==[]

    timeline=c.related(1)
    assert timeline['anchor']['id']==1 and all(x['id']!=1 for x in timeline['items'])
    assert len({x['id'] for x in timeline['items']})==len(timeline['items'])
