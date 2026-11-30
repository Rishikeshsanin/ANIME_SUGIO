"""Bounded guest-preview smoke against the actual public-mode container.
Not a sustained load test; never runs against third-party hosts by default.
"""
import concurrent.futures
import json
import sys
import time
import urllib.error
import urllib.request
import statistics
from urllib.parse import urlsplit

base=sys.argv[1].rstrip("/")
assert urlsplit(base).hostname in {"127.0.0.1","localhost"}

def request(path,data=None):
    start=time.monotonic()
    body=None if data is None else json.dumps(data).encode()
    req=urllib.request.Request(base+path,data=body,headers={"Content-Type":"application/json"} if body else {})
    try:
        with urllib.request.urlopen(req,timeout=120) as response:
            return response.status,response.read(),time.monotonic()-start
    except urllib.error.HTTPError as e:
        return e.code,e.read(),time.monotonic()-start

assert request("/api/account/session")[1]==b'{"enabled":false}'
assert request("/docs")[0]==404
assert request("/api/catalog-license")[0]==200
assert request("/api/catalog-manifest")[0]==200
assert request("/")[0]==200
jobs=[("/api/catalog?q=Cowboy%20Bebop",None),("/api/recommend",{"seeds":[1],"count":6}),("/api/recommend",{"seeds":[1],"count":6}),("/api/recommend",{"seeds":[1],"count":6})]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(lambda job:request(*job),jobs))
assert results[0][0]==200 and json.loads(results[0][1])["items"]
assert all(code in {200,429,503} for code,_,_ in results)
assert any(code==200 and json.loads(body)["items"] for code,body,_ in results[1:])
for code,body,_ in results[1:]:
    if code==200:assert all(item["id"]!=1 for item in json.loads(body)["items"])
code,body,elapsed=request("/api/recommend",{"seeds":[1],"count":6})
assert code==200 and json.loads(body)["items"]
print(json.dumps({"concurrent_statuses":[code for code,_,_ in results],"median_seconds":round(statistics.median(t for _,_,t in results),3),"recovery_seconds":round(elapsed,3),"mode":"0.1 CPU / 512 MiB local guest preview; not production capacity"}))
