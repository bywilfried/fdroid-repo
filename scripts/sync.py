#!/usr/bin/env python3
"""Stage official APKs, verify them, sign an F-Droid index and export an APK-free site."""
import base64
from datetime import datetime
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
PUBLIC = ROOT / "public"
APP_FILE = ROOT / "apps.json"

def get(url, api=False):
    headers = {"User-Agent": "bywilfried-fdroid-repo"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        if os.getenv("GH_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 4:
                print(f"Download failed after 5 attempts: {url}: {error}", flush=True)
                raise
            delay = 2 ** (attempt + 1)
            if isinstance(error, urllib.error.HTTPError):
                retry_after = error.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    delay = max(delay, min(int(retry_after), 120))
            print(f"Temporary download error ({attempt + 1}/5): {url}: {error}; retry in {delay}s", flush=True)
            time.sleep(delay)

def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def emit(name, value):
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"{name}={value}\n")

def summary(value):
    print(value)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write(value + "\n")

def select_apk(app, release, rules):
    """Select by actual Android identity, never by the release asset filename."""
    matches = []
    for asset in release["assets"]:
        if asset["state"] != "uploaded" or not asset["name"].lower().endswith(".apk"):
            continue
        url = asset["browser_download_url"]
        parsed = urllib.parse.urlsplit(url)
        expected_path = "/" + app["repo"] + "/releases/download/"
        if parsed.scheme != "https" or parsed.netloc != "github.com" or not parsed.path.lower().startswith(expected_path.lower()):
            raise RuntimeError("Unexpected release URL: " + url)
        data = get(url)
        digest = sha(data)
        if len(data) != asset["size"] or (asset.get("digest") and asset["digest"] != "sha256:"+digest):
            raise RuntimeError("Release asset size/hash mismatch: " + asset["name"])
        cache = WORK / "downloads"
        cache.mkdir(exist_ok=True)
        temp = cache / (str(asset["id"]) + ".apk")
        temp.write_bytes(data)
        try:
            badging = run(tool("aapt"), "dump", "badging", str(temp))
            pkg = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'", badging, re.M)
            if not pkg or "application-debuggable" in badging or re.search(r"(?i)(?:^|[-_.\s])(?:dev|debug|nightly|alpha|beta|rc)(?:$|[-_.\s\d])", pkg[3]):
                continue
            for rule in rules:
                if pkg[1] == rule["package"]:
                    matches.append((asset, rule))
        except subprocess.CalledProcessError:
            summary("Skipping unreadable APK: " + asset["name"])
    return matches

def candidates(app):
    release = json.loads(get("https://api.github.com/repos/" + app["repo"] + "/releases/latest", api=True))
    if release["draft"] or release["prerelease"]:
        raise RuntimeError("Not an official release: " + app["repo"])
    matches = select_apk(app, release, app["assets"])
    if len(matches) != 1:
        raise RuntimeError(f"{app['repo']}: expected exactly one official APK by package ID; found {len(matches)}")
    asset, rule = matches[0]
    return app, release, asset, rule

def historical_candidates(selected):
    result = []
    for app, latest_release, _, latest_rule in selected:
        page = 1
        while True:
            api = "https://api.github.com/repos/" + app["repo"] + f"/releases?per_page=100&page={page}"
            releases = json.loads(get(api, api=True))
            for release in releases:
                if release["id"] == latest_release["id"] or release["draft"] or release["prerelease"]:
                    continue
                matches = select_apk(app, release, [latest_rule])
                if len(matches) != 1:
                    summary(f"Skipping historical release {app['repo']} {release['tag_name']}: no unique matching APK")
                    continue
                asset, rule = matches[0]
                result.append((app, release, asset, dict(rule, historical=True)))
            if len(releases) < 100:
                break
            page += 1
    return result

def github_contents(app, path, optional=False, ref="main"):
    endpoint = "https://api.github.com/repos/" + app["repo"] + "/contents/" + urllib.parse.quote(path, safe="/") + "?ref=" + urllib.parse.quote(ref, safe="")
    try:
        return json.loads(get(endpoint, api=True))
    except urllib.error.HTTPError as error:
        if optional and error.code == 404:
            return []
        raise

def discover_graphics(app, release_ref):
    """Use the tagged Android launcher icon and public store screenshots."""
    settings = app["graphics"]
    folder = settings["directory"]
    entries = github_contents(app, folder, settings.get("optionalDirectory", False))
    graphics = []
    def add(entry, destination, ref="main"):
        if entry["type"] != "file" or not re.fullmatch(r"[a-f0-9]{40}", entry["sha"]):
            raise RuntimeError("Unexpected graphics source: " + str(entry["path"]))
        if entry["size"] <= 0 or entry["size"] > 20 * 1024 * 1024:
            raise RuntimeError("Unexpected graphics size: " + entry["path"])
        graphics.append({"path":entry["path"], "destination":destination, "sha":entry["sha"], "size":entry["size"], "ref":ref})
    for item in entries:
        name = item["name"]
        if item["type"] == "file" and name in ("featureGraphic.png", "promoGraphic.png"):
            add(item, name)
        elif item["type"] == "dir" and name == "phoneScreenshots":
            for image in sorted(github_contents(app, item["path"]), key=lambda item:item["name"]):
                if image["type"] == "file" and re.fullmatch(r"[A-Za-z0-9_.-]+\.(png|jpe?g)", image["name"], re.I):
                    add(image, "phoneScreenshots/" + image["name"])
    icon_path = settings.get("releaseIcon", folder + "/icon.png")
    add(github_contents(app, icon_path, ref=release_ref), "icon.png", ref=release_ref)
    return sorted(graphics,key=lambda item:item["destination"])

def stage_graphics(app, package, images, repo):
    """Stage images in fdroidserver's native localized repository structure."""
    for image in images:
        url = "https://raw.githubusercontent.com/" + app["repo"] + "/" + urllib.parse.quote(image["ref"], safe="") + "/" + urllib.parse.quote(image["path"], safe="/")
        data = get(url)
        git_sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if len(data) != image["size"] or git_sha != image["sha"]:
            raise RuntimeError("Graphics changed during sync: " + image["path"])
        if not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")):
            raise RuntimeError("Invalid image: " + image["path"])
        target = repo / package / "en-US" / image["destination"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    icon = next(i for i in images if i["destination"] == "icon.png")
    summary(f"  Official launcher icon: {icon['ref']}:{icon['path']} ({icon['sha']})")
    summary(f"  Store graphics: 1 icon, {sum(i['destination'].startswith('phoneScreenshots/') for i in images)} phone screenshots")

def tool(name):
    sdk = Path(os.environ["ANDROID_HOME"])
    exe = sdk / "build-tools" / "35.0.0" / name
    if not exe.is_file():
        raise RuntimeError(f"Android build-tools 35.0.0 missing: {exe}")
    return str(exe)

def write_icon(path):
    # A simple original blue square with a white download arrow.
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t+d) & 0xffffffff)
    rows = bytearray()
    for y in range(64):
        rows.append(0)
        for x in range(64):
            arrow = (28 <= x <= 35 and 12 <= y <= 33) or (30 <= y <= 45 and abs(x-31.5) <= 46-y) or (16 <= x <= 47 and 49 <= y <= 53)
            rows.extend((255,255,255) if arrow else (36,78,152))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",64,64,8,2,0,0,0)) + chunk(b"IDAT",zlib.compress(rows)) + chunk(b"IEND",b""))

def release_timestamp_ms(release):
    """Use the official GitHub publication date, never the download date."""
    value = release.get("published_at")
    if not isinstance(value, str) or not value:
        raise ValueError("Missing publication date for release " + str(release.get("tag_name", "")))
    published = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if published.tzinfo is None or published.utcoffset() is None or published.timestamp() <= 0:
        raise ValueError("Invalid publication date: " + value)
    # GitHub release dates have second precision; fdroidserver preserves it.
    return int(published.timestamp()) * 1000


def verify_release_dates(repo, records, index_v2):
    """Reject a generated catalogue if F-Droid loses the release dates."""
    expected = {(r["package"], r["sha256"]): r["publishedAtMillis"] for r in records}
    dates_by_package = {}
    for (package, _), added in expected.items():
        dates_by_package.setdefault(package, []).append(added)

    index_v1 = json.loads((repo / "index-v1.json").read_text())
    actual_v1 = {(package, apk["hash"].lower()): apk.get("added")
                 for package, apks in index_v1["packages"].items() for apk in apks}
    actual_v2 = {(package, version["file"]["sha256"].lower()): version.get("added")
                 for package, details in index_v2["packages"].items()
                 for version in details["versions"].values()}
    if actual_v1 != expected or actual_v2 != expected:
        raise RuntimeError("Index release dates do not match verified GitHub publication dates")

    apps_v1 = {app["packageName"]: app for app in index_v1["apps"]}
    for package, dates in dates_by_package.items():
        for metadata in (apps_v1[package], index_v2["packages"][package]["metadata"]):
            if metadata.get("added") != min(dates) or metadata.get("lastUpdated") != max(dates):
                raise RuntimeError("Incorrect application added/lastUpdated date: " + package)
    summary(f"Verified GitHub publication dates in both F-Droid indexes ({len(expected)} APKs).")


def inspect(candidates_list, repo, graphics):
    records = []
    latest = {}
    seen = set()
    summary("## Official release APK verification")
    for app, release, asset, rule in candidates_list:
        historical = rule.get("historical", False)
        label = app["repo"] + " " + release["tag_name"]
        data = (WORK / "downloads" / (str(asset["id"]) + ".apk")).read_bytes()
        digest = sha(data)
        if len(data) != asset["size"] or (asset.get("digest") and asset["digest"] != "sha256:"+digest):
            raise RuntimeError("Release asset size/hash mismatch: " + asset["name"])
        temp = repo / "incoming.apk"
        temp.write_bytes(data)
        try:
            cert = run(tool("apksigner"), "verify", "--print-certs", str(temp))
            fingerprints = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)$", cert, re.M)
            if not fingerprints:
                raise ValueError("No verified signing certificate")
            fingerprints = sorted(fp.lower() for fp in fingerprints)
            expected = rule.get("signer_sha256")
            if expected and expected.lower().replace(":","") not in fingerprints:
                raise ValueError("Unexpected certificate")
            badging = run(tool("aapt"), "dump", "badging", str(temp))
            pkg = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'", badging, re.M)
            if not pkg or pkg[1] != rule["package"] or "application-debuggable" in badging:
                raise ValueError("Different package ID or debug APK" + (": " + pkg[1] if pkg else ""))
            if re.search(r"(?i)(?:^|[-_.\s])(?:dev|debug|nightly|alpha|beta|rc)(?:$|[-_.\s\d])", pkg[3]):
                raise ValueError("Non-release version: " + pkg[3])
            if historical:
                current = latest[app["repo"]]
                if fingerprints != current["signers"]:
                    raise ValueError("Different signing certificate")
                if int(pkg[2]) >= current["versionCode"] or (pkg[1],int(pkg[2])) in seen:
                    raise ValueError("Duplicate or non-older versionCode")
        except (ValueError, subprocess.CalledProcessError) as error:
            temp.unlink(missing_ok=True)
            if not historical:
                raise
            summary(f"- Skipped historical APK {label}: {error}")
            continue
        name = f"{pkg[1]}_{pkg[2]}_{digest[:12]}.apk"
        published_ms = release_timestamp_ms(release)
        staged = temp.rename(repo / name)
        # fdroidserver 2.4.2 reads mtime with --use-date-from-apk.
        # Set the timestamp only; the verified APK bytes stay untouched.
        published_ns = published_ms * 1_000_000
        os.utime(staged, ns=(published_ns, published_ns))
        record = {"package":pkg[1], "versionCode":int(pkg[2]), "versionName":pkg[3], "name":name,
                  "sha256":digest, "size":len(data), "url":asset["browser_download_url"], "signers":fingerprints,
                  "repository":app["repo"], "tag":release["tag_name"],
                  "publishedAt":release["published_at"], "publishedAtMillis":published_ms}
        if not historical:
            stage_graphics(app, pkg[1], graphics[app["repo"]], repo)
            meta = {"Name": app["name"], "Summary": app["summary"], "Description": app["description"],
                    "AuthorName":"by Wilfried", "AuthorWebSite":"https://apps.bywilfried.fr",
                    "SourceCode": "https://github.com/" + app["repo"],
                    "IssueTracker": "https://github.com/" + app["repo"] + "/issues",
                    "WebSite": "https://github.com/" + app["repo"],
                    "AutoName": app["name"], "CurrentVersion": pkg[3], "CurrentVersionCode": int(pkg[2])}
            localized = app.get("localized", {})
            if localized:
                # The v2 index treats plain YAML fields as exclusive English values.
                # Supply both English and translations via localized text files.
                localized = {"en-US": {field:app[field] for field in ("name", "summary", "description")}, **localized}
                for field in ("Name", "Summary", "Description"):
                    meta.pop(field, None)
            (WORK / "metadata" / (pkg[1] + ".yml")).write_text(json.dumps(meta, ensure_ascii=False))
            for locale, fields in localized.items():
                directory = WORK / "metadata" / pkg[1] / locale
                directory.mkdir(parents=True, exist_ok=True)
                for field in ("name", "summary", "description"):
                    if field in fields:
                        (directory / (field + ".txt")).write_text(fields[field] + "\n", encoding="utf-8")
            latest[app["repo"]] = record
        release_notes = (release.get("body") or "").strip()
        if release_notes:
            notes = WORK / "metadata" / pkg[1] / "en-US" / "changelogs"
            notes.mkdir(parents=True, exist_ok=True)
            (notes / (pkg[2] + ".txt")).write_text(release_notes[:500], encoding="utf-8")
        records.append(record)
        seen.add((pkg[1],int(pkg[2])))
        summary(f"- **{app['name']}**: {pkg[3]} ({pkg[1]}) — " + ("historical release" if historical else "latest release") + " — signer SHA-256: " + ", ".join(fingerprints))
    return records

def latest_per_repo(records):
    result = {}
    for record in records:
        name = record["repository"]
        if name not in result or record["versionCode"] > result[name]["versionCode"]:
            result[name] = record
    return result

def main():
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(PUBLIC, ignore_errors=True)
    repo = WORK / "repo"
    repo.mkdir(parents=True)
    (WORK / "metadata").mkdir()
    apps = json.loads(APP_FILE.read_text())
    selected = [candidates(app) for app in apps]
    graphics = {app["repo"]:discover_graphics(app, release["tag_name"]) for app, release, _, _ in selected}
    selected.extend(historical_candidates(selected))
    url = os.getenv("FDROID_REPO_URL", "").rstrip("/")
    if url and (not url.startswith("https://") or urllib.parse.urlsplit(url).path != "/fdroid/repo"):
        raise RuntimeError("FDROID_REPO_URL must be https://HOST/fdroid/repo")
    stamp = {"schema":2,"config":sha(APP_FILE.read_bytes()+Path(__file__).read_bytes()),"repoUrl":url,
             "assets":[{"repo":a["repo"],"tag":r["tag_name"],"id":s["id"],"published":r["published_at"],"updated":s["updated_at"],"size":s["size"],"digest":s.get("digest")} for a,r,s,_ in selected]}
    stamp["graphics"] = graphics
    previous = None
    if url:
        try:
            previous = json.loads(get(url + "/catalog-manifest.json?sync=" + str(time.time_ns())))
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            # A new dedicated Netlify site has no catalogue yet.
            pass
    if previous and previous.get("source") == stamp and os.getenv("FORCE_SYNC") != "true":
        summary("No release or configuration changes. Skipping publication.")
        emit("ready", "false")
        return
    records = inspect(selected, repo, graphics)
    # Verify continuity against the last published catalogue. A changed package ID is a new Android app.
    if previous:
        by_repo = latest_per_repo(previous.get("apks",[]))
        for record in latest_per_repo(records).values():
            old = by_repo.get(record["repository"])
            if old and (old["package"] != record["package"] or sorted(old["signers"]) != record["signers"]):
                raise RuntimeError("Package/signer changed for " + record["repository"] + "; review and explicitly migrate the published catalogue.")
            if old and record["versionCode"] < old["versionCode"]:
                raise RuntimeError("Version downgrade: " + record["repository"])
        previous_versions = {(r["package"],r["versionCode"]):r["sha256"] for r in previous.get("apks",[])}
        for record in records:
            old_digest = previous_versions.get((record["package"],record["versionCode"]))
            if old_digest and old_digest != record["sha256"]:
                raise RuntimeError("Replaced APK without a new versionCode: "+record["repository"]+" "+record["versionName"])
    key_b64 = os.getenv("FDROID_KEYSTORE_BASE64")
    password = os.getenv("FDROID_KEYSTORE_PASSWORD")
    if not (url and key_b64 and password):
        summary("Verification only: set FDROID_REPO_URL and the repository signing secrets to build the signed index.")
        emit("ready", "false")
        return
    key = WORK / "repo.jks"
    key.write_bytes(base64.b64decode(key_b64, validate=True))
    key.chmod(0o600)
    config = {"repo_url":url, "repo_name":"by Wilfried Apps", "repo_description":"Official Android application releases by Wilfried.",
              "repo_icon":"icon.png","archive_older":0,"make_current_version_link":False,"repo_keyalias":"fdroidrepo",
              "keystore":str(key),"keystorepass":password,"keypass":password,"sdk_path":os.environ["ANDROID_HOME"],
              "apksigner":tool("apksigner")}
    cfg = WORK / "config.yml"
    cfg.write_text(json.dumps(config))
    cfg.chmod(0o600)
    write_icon(repo / "icons" / "icon.png")
    try:
        certificate = subprocess.check_output(["keytool","-exportcert","-keystore",str(key),
                                               "-alias","fdroidrepo","-storepass:env","FDROID_KEYSTORE_PASSWORD"])
        repo_fingerprint = sha(certificate).upper()
        subprocess.run(["fdroid","update","--create-metadata","--use-date-from-apk"],cwd=WORK,check=True)
    finally:
        cfg.unlink(missing_ok=True)
        key.unlink(missing_ok=True)
    for required in ("entry.jar","index-v2.json","index-v1.jar"):
        if not (repo / required).is_file():
            raise RuntimeError("Missing expected signed repository output: "+required)
    # F-Droid's generated index must describe exactly the verified APKs.
    index = json.loads((repo / "index-v2.json").read_text())
    indexed = {}
    for package, details in index["packages"].items():
        for version in details["versions"].values():
            file = version["file"]
            indexed[file["name"].lstrip("/")] = (package, file["sha256"].lower())
    expected = {r["name"]:(r["package"],r["sha256"]) for r in records}
    if indexed != expected:
        raise RuntimeError("Index and verified APK set differ")
    verify_release_dates(repo, records, index)
    for record in records:
        metadata = index['packages'][record['package']]['metadata']
        if metadata.get('authorName') != 'by Wilfried':
            raise RuntimeError('Missing signed author name: ' + record['package'])
        app_config = next(a for a in apps if a["repo"] == record["repository"])
        localized = app_config.get("localized", {})
        if localized:
            localized = {"en-US": {field:app_config[field] for field in ("name", "summary", "description")}, **localized}
        for locale, fields in localized.items():
            for field, value in fields.items():
                if metadata.get(field, {}).get(locale, "").strip() != value.strip():
                    raise RuntimeError(f"Missing signed localized {field} for {record['package']} ({locale})")
        if not metadata.get('icon'):
            raise RuntimeError('Missing signed store icon: ' + record['package'])
        expected_screenshots = sum(i['destination'].startswith('phoneScreenshots/') for i in graphics[record['repository']])
        if expected_screenshots and not metadata.get('screenshots'):
            raise RuntimeError('Missing signed screenshots: ' + record['package'])
    target = PUBLIC / "fdroid" / "repo"
    shutil.copytree(repo, target, ignore=shutil.ignore_patterns("*.apk","*.apk.asc","status","*.log"))
    redirects = []
    for r in records:
        redirects.append("/fdroid/repo/" + r["name"] + " " + r["url"] + " 302")
    (PUBLIC / "_redirects").write_text("\n".join(redirects)+"\n")
    (PUBLIC / "_headers").write_text("/fdroid/repo/*\n  Cache-Control: public, max-age=60\n")
    (target / "catalog-manifest.json").write_text(json.dumps({"source":stamp,"apks":records,"repoFingerprint":repo_fingerprint},indent=2))
    link = html.escape(url + "?fingerprint=" + repo_fingerprint)
    summary("Repository fingerprint: " + repo_fingerprint)
    items = "".join("<li>"+html.escape(r["repository"].split("/")[-1])+" "+html.escape(r["versionName"])+"</li>" for r in latest_per_repo(records).values())
    page = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>by Wilfried Apps</title><h1>by Wilfried Apps</h1><p><a href="https://fdroid.link/#{link}" style="display:inline-block;padding:12px 18px;border-radius:8px;background:#215b38;color:white;text-decoration:none;font-weight:bold">Add to F-Droid / Neo Store</a></p><p>Or add the repository manually using this address:</p><p style="overflow-wrap:anywhere"><a href="{link}">{link}</a></p><ul>{items}</ul></html>'
    (PUBLIC / "index.html").write_text(page)
    (target / "index.html").write_text(page)
    if list(PUBLIC.rglob("*.apk")):
        raise RuntimeError("An APK would be duplicated on Netlify")
    summary("Signed static catalogue built. APKs are served by GitHub Releases through 302 redirects.")
    emit("ready", "true")

if __name__ == "__main__":
    main()
