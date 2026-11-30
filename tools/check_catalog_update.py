"""Read-only upstream refresh candidate check.

Only the existing attributed upstream, a strictly validated GitHub release
asset, bounded size and published SHA-256 are accepted. Never edits the
pinned runtime importer, pushes a commit, or deploys.
"""
import argparse
import hashlib
import json
import re
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from .import_open_catalog import RELEASE, SHA256, SIZE, convert
from sugio.service import Catalog

API="https://api.github.com/repos/cedya77/anime-offline-database/releases/latest"
BASE="https://github.com/cedya77/anime-offline-database/releases/download/"
MAX_BYTES=150*1024*1024
HEADERS={"User-Agent":"AnimeSugioCatalogReview/2.0","Accept":"application/vnd.github+json"}

def release_key(tag):
    if not isinstance(tag,str) or not re.fullmatch(r"20\d{2}-(0[1-9]|[1-4]\d|5[0-3])",tag):
        raise ValueError("Unexpected release tag")
    return tuple(map(int,tag.split("-")))

def validated_asset(payload):
    if payload.get("draft") or payload.get("prerelease"):raise ValueError("Release is not stable")
    tag=payload.get("tag_name")
    release_key(tag)
    assets=[a for a in payload.get("assets",[]) if a.get("name")=="anime-offline-database.jsonl"]
    if len(assets)!=1:raise ValueError("Expected one JSONL asset")
    asset=assets[0]
    url=BASE+tag+"/anime-offline-database.jsonl"
    if asset.get("browser_download_url")!=url:raise ValueError("Unexpected download source")
    size=asset.get("size")
    digest=asset.get("digest","")
    if type(size) is not int or not 0<size<=MAX_BYTES or not isinstance(digest,str) or not re.fullmatch(r"sha256:[a-f0-9]{64}",digest):
        raise ValueError("Missing or invalid published asset size/digest")
    return {"release":tag,"source_url":url,"source_sha256":digest[7:],"source_bytes":size,"published_at":payload.get("published_at")}

def fetch_json():
    with urllib.request.urlopen(urllib.request.Request(API,headers=HEADERS),timeout=30) as response:
        raw=response.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError("Release metadata too large")
    return json.loads(raw)

def download(asset,target):
    digest=hashlib.sha256();size=0
    request=urllib.request.Request(asset["source_url"],headers={"User-Agent":HEADERS["User-Agent"]})
    with urllib.request.urlopen(request,timeout=60) as response,target.open("wb") as out:
        endpoint=urlsplit(response.geturl())
        if endpoint.scheme!="https" or endpoint.hostname not in {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"}:
            raise ValueError("Unexpected release redirect")
        while chunk:=response.read(1024*1024):
            size+=len(chunk)
            if size>asset["source_bytes"]:raise ValueError("Asset exceeds published size")
            digest.update(chunk);out.write(chunk)
    if size!=asset["source_bytes"] or digest.hexdigest()!=asset["source_sha256"]:
        raise ValueError("Asset digest or size mismatch")

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,default=Path("catalog-review"));p.add_argument("--verify-current",action="store_true");args=p.parse_args()
    asset=validated_asset(fetch_json())
    old=release_key(RELEASE);new=release_key(asset["release"])
    if new<old:raise ValueError("Upstream release unexpectedly older than runtime pin")
    if new==old and (asset["source_sha256"]!=SHA256 or asset["source_bytes"]!=SIZE):
        raise ValueError("Existing release changed without version change")
    args.output.mkdir(parents=True,exist_ok=True)
    report={**asset,"runtime_release":RELEASE,"state":"up_to_date" if new==old else "candidate_requires_review","automatic_deployment":False}
    if new>old or args.verify_current:
        with tempfile.TemporaryDirectory() as directory:
            raw=Path(directory)/"source.jsonl";download(asset,raw)
            target=args.output/"catalog-candidate.csv"
            stats=convert(raw,target)
        manifest={"source":"cedya77/anime-offline-database; derived from manami-project/anime-offline-database","release":asset["release"],"source_url":asset["source_url"],"source_sha256":asset["source_sha256"],"license":"ODbL-1.0 + DbCL-1.0","derived_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"stats":stats,"limitations":"MAL-ID subset only; ratings and audience unknown, no artwork or precise airing times"}
        target.with_suffix(".manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        c=Catalog(target)
        assert len(c.df)==stats["imported"] and len(c.by_id)==len(c.df)
        assert c.search("Cowboy Bebop")["total"]>0
        assert c.search(year=2026)["total"]>0
        result=c.recommend([1])
        assert result and all(x["id"]!=1 for x in result)
        report.update({"validated_rows":len(c.df),"candidate_sha256":manifest["derived_sha256"],"smoke":"passed"})
        # Derived snapshot is not automatically published as an Actions artifact.
        target.unlink();target.with_suffix(".manifest.json").unlink()
    (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
