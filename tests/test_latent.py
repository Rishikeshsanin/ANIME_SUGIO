import numpy as np
import pandas as pd
import pytest
from sugio.service import Catalog
from sugio.latent import LatentRanker

def test_latent_determinism_and_exclusions(tmp_path):
    rows=[
        (1,"Seed","Action, Drama","TV",12,8,100,"action drama hero adventure"),
        (2,"Shared","Action, Drama","TV",12,8,100,"action drama hero adventure"),
        (3,"Similar","Action, Drama","TV",12,8,100,"action drama hero adventure"),
        (4,"Restricted","Hentai, Action","TV",12,8,100,"action drama hero adventure"),
        (5,"Elsewhere","Romance","Movie",1,8,100,"romance school comedy"),
        (6,"Elsewhere Two","Romance","Movie",1,8,100,"romance school comedy"),
    ]
    path=tmp_path/"fixture.csv"
    pd.DataFrame(rows,columns=["anime_id","name","genre","type","episodes","rating","members","tags"]).to_csv(path,index=False)
    c=Catalog(path); a=LatentRanker(c,4);b=LatentRanker(c,4)
    assert a.vectors.dtype==np.float32
    assert np.isfinite(a.vectors).all()
    assert np.allclose(a.vectors,b.vectors,atol=1e-5)
    results=a.recommend([1],exclude=[2])
    assert [x["id"] for x in results]==[3]
    assert results==a.recommend([1,1],exclude=[2])
    assert all(0<=x["lexical_similarity"]<=1 and 0<=x["latent_similarity"]<=1 for x in results)
    assert a.recommend([1],max_episodes=1)==[]
    with pytest.raises(ValueError):a.recommend([4])
