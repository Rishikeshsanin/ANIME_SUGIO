import pytest
from tools.check_catalog_update import validated_asset,release_key,MAX_BYTES

def fixture():
    return {"tag_name":"2026-48","draft":False,"prerelease":False,"assets":[{"name":"anime-offline-database.jsonl","browser_download_url":"https://github.com/cedya77/anime-offline-database/releases/download/2026-48/anime-offline-database.jsonl","size":12345,"digest":"sha256:"+"a"*64}]}

def test_valid_release():
    x=validated_asset(fixture())
    assert x["release"]=="2026-48" and x["source_sha256"]=="a"*64
    assert release_key("2026-48")>release_key("2026-47")

@pytest.mark.parametrize("key,value",[("size",MAX_BYTES+1),("size",True),("digest","sha256:no"),("browser_download_url","https://example.org/file")])
def test_invalid_asset(key,value):
    x=fixture();x["assets"][0][key]=value
    with pytest.raises(ValueError):validated_asset(x)

def test_invalid_release():
    x=fixture();x["tag_name"]="latest"
    with pytest.raises(ValueError):validated_asset(x)
    x=fixture();x["draft"]=True
    with pytest.raises(ValueError):validated_asset(x)
