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

def media_files(value):
    if isinstance(value, dict):
        if "name" in value and "sha256" in value:
            yield value
        else:
            for child in value.values():
                yield from media_files(child)
    elif isinstance(value,list):
        for child in value:
            yield from media_files(child)
index=json.loads((repo/"index-v2.json").read_text())
for package,details in index["packages"].items():
    meta=details["metadata"]
    files=list(media_files(meta.get("icon",{})))+list(media_files(meta.get("screenshots",{})))+list(media_files(meta.get("featureGraphic",{})))
    if not files:
        raise RuntimeError("No signed media files for "+package)
    for info in files:
        data,_=fetch(base+"/"+info["name"].lstrip("/"))
        if hashlib.sha256(data).hexdigest()!=info["sha256"]:
            raise RuntimeError("Invalid deployed graphic: "+info["name"])
    print("Verified graphics",package,len(files))
