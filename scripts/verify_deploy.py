#!/usr/bin/env python3
"""Verify the deployed index and that APK redirects return the exact signed bytes."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

base=sys.argv[1].rstrip("/")+"/fdroid/repo"
repo=Path("public/fdroid/repo")
manifest=json.loads((repo/"catalog-manifest.json").read_text())

def fetch(url):
    request=urllib.request.Request(url,headers={"User-Agent":"bywilfried-fdroid-repo-test"})
    with urllib.request.urlopen(request,timeout=120) as response:
        return response.read(),response.geturl()

for name in ("entry.jar","index-v1.jar","index-v2.json","catalog-manifest.json"):
    actual,_=fetch(base+"/"+name)
    if actual!=(repo/name).read_bytes():
        raise RuntimeError("Published index differs: "+name)
for apk in manifest["apks"]:
    data,final=fetch(base+"/"+apk["name"])
    if not final.startswith("https://") or len(data)!=apk["size"] or hashlib.sha256(data).hexdigest()!=apk["sha256"]:
        raise RuntimeError("Invalid APK redirect: "+apk["name"])
    print("Verified",apk["package"],apk["versionName"])
