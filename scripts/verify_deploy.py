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

def fetch(url, fresh=False):
    headers={"User-Agent":"bywilfried-fdroid-repo-test"}
    if fresh:
        headers.update({"Cache-Control":"no-cache", "Pragma":"no-cache"})
    request=urllib.request.Request(url,headers=headers)
    with urllib.request.urlopen(request,timeout=120) as response:
        return response.read(),response.geturl()

# The two public web entry points must also serve the current generated page.
for path, page_url in ((Path("public/index.html"), sys.argv[1].rstrip("/") + "/"),
                       (repo / "index.html", base + "/index.html")):
    expected = path.read_bytes()
    actual, _ = fetch(page_url + "?verify=" + hashlib.sha256(expected).hexdigest(), fresh=True)
    if actual != expected:
        raise RuntimeError("Published web page differs: " + page_url)
    print("Verified web page", page_url, flush=True)

# Signed index files must match the generated outputs byte for byte.
for name in ("entry.jar","index-v1.jar","index-v2.json"):
    expected=(repo/name).read_bytes()
    actual,_=fetch(base+"/"+name, fresh=True)
    if actual!=expected:
        raise RuntimeError("Published index differs: "+name)
    print("Verified signed index",name,flush=True)

# The manifest is auxiliary JSON, not the signed F-Droid index. Compare all
# parsed fields (ignoring serialization whitespace/key order) and bypass
# cached responses for this deployment. Never accept a stale source or APK set.
name="catalog-manifest.json"
expected=(repo/name).read_bytes()
actual,_=fetch(base+"/"+name+"?verify="+hashlib.sha256(expected).hexdigest(), fresh=True)
try:
    deployed=json.loads(actual)
except (ValueError, UnicodeError) as error:
    raise RuntimeError("Published catalogue manifest is not valid JSON") from error
if deployed!=manifest:
    differences=sorted(key for key in set(manifest)|set(deployed) if manifest.get(key)!=deployed.get(key)) if isinstance(deployed,dict) else ["document type"]
    raise RuntimeError("Published catalogue manifest differs in: "+", ".join(differences)
                       +" (expected SHA-256 "+hashlib.sha256(expected).hexdigest()
                       +", served SHA-256 "+hashlib.sha256(actual).hexdigest()+")")
print("Verified catalogue manifest",flush=True)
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
