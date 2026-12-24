"""Resolve and plan builds for the supported Simple Voice Chat Fabric versions."""

import base64
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "upstream.json"
SERIES = ("1.21.11", "26.1", "26.2", "26.3", "26.4")
MODRINTH = "https://api.modrinth.com/v2/project/9eGKb6K1/version"
UPSTREAM = "https://api.github.com/repos/henkelmax/simple-voice-chat"
REPOSITORY = "Mangocraft-Org/mango-SVC"
REPOSITORY_URL = f"https://github.com/{REPOSITORY}"
RELEASES = f"https://api.github.com/repos/{REPOSITORY}/releases"
MOD_VERSION = re.compile(r"(\d+\.\d+\.\d+)\+(\d+\.\d+(?:\.\d+)?)")
LEGACY_MOD_VERSION = re.compile(r"(1\.\d+\.\d+)-(\d+\.\d+\.\d+)")


def get_json(url, *, missing_ok=False, **params):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": f"{REPOSITORY} (GitHub Actions)"}
    if url.startswith("https://api.github.com/") and (token := os.environ.get("GH_TOKEN")):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if not (missing_ok and error.code == 404):
            raise
        return None


def numbers(version):
    return tuple(map(int, version.split(".")))


def version_parts(version):
    if match := MOD_VERSION.fullmatch(version):
        return match.groups()
    if match := LEGACY_MOD_VERSION.fullmatch(version):
        game, mod = match.groups()
        return mod, game
    return None


def series_for(game):
    if game.startswith("1."):
        return game
    return game.rsplit(".", 1)[0] if game.count(".") == 2 else game


def patch_files(series):
    connection = "voice-connection-26.1.patch" if series in ("1.21.11", "26.1") else "voice-connection.patch"
    return ROOT / "patches/mangocraft-voice.patch", ROOT / "patches" / connection


def candidates(versions):
    latest = {}
    for item in versions:
        if not item["version_number"].startswith("fabric-") or item["version_type"] not in ("release", "beta"):
            continue
        version = item["version_number"].removeprefix("fabric-")
        parts = version_parts(version)
        if not parts:
            continue
        mod, game = parts
        series = series_for(game)
        if series not in SERIES or game not in item["game_versions"]:
            continue
        published = datetime.fromisoformat(item["date_published"].replace("Z", "+00:00"))
        key = (numbers(mod), numbers(game), published)
        if series not in latest or key > latest[series][0]:
            latest[series] = (key, {
                "version": version,
                "minecraft": game,
                "games": sorted((v for v in item["game_versions"] if re.fullmatch(r"\d+\.\d+(?:\.\d+)?", v) and series_for(v) == series), key=numbers),
                "modrinth_id": item["id"],
                "series": series,
            }, published)
    missing = set(SERIES) - latest.keys()
    if missing:
        raise SystemExit(f"No published Fabric version found for {', '.join(sorted(missing))}")
    return [(latest[series][1], latest[series][2]) for series in SERIES]


def with_source(version, published, locked):
    if version["modrinth_id"] == locked.get("modrinth_id"):
        return {**version, "commit": locked["commit"], "java": locked["java"]}
    series = version["series"]
    for branch in (f"2.6.x/{series}", series):
        commits = get_json(f"{UPSTREAM}/commits", missing_ok=True, sha=branch,
                           until=published.isoformat(timespec="seconds"), per_page=1)
        if not commits:
            continue
        commit = commits[0]["sha"]
        data = get_json(f"{UPSTREAM}/contents/gradle.properties", ref=commit)
        properties = dict(re.findall(r"^([a-z_]+)\s*=\s*(\S+)\s*$", base64.b64decode(data["content"]).decode(), re.M))
        if properties.get("mod_version") == version["version"] and properties.get("minecraft_version") in version["games"]:
            return {**version, "commit": commit, "java": int(properties["java_version"])}
    raise SystemExit(f"No matching source commit found for {version['version']}")


def filenames(version):
    jar = f"mango-svc-fabric-{version['version']}.jar"
    return jar, f"{jar}.sha256"


def complete_release(version, release):
    if not release or release.get("draft", release.get("isDraft")):
        return False
    ready = {asset["name"] for asset in release["assets"] if asset["size"] > 0}
    return set(filenames(version)) <= ready


def plan(locked):
    versions = get_json(MODRINTH, loaders='["fabric"]', include_changelog="false")
    result = []
    for version, published in candidates(versions):
        series = version["series"]
        version = with_source(version, published, locked.get(series, {}))
        digest = hashlib.sha256()
        for path in (*patch_files(series), ROOT / "scripts/build.sh"):
            digest.update(path.read_bytes())
        digest.update(version["commit"].encode())
        version["tag"] = f"mango-svc-{version['version']}-{digest.hexdigest()[:10]}"
        result.append(version)
    return result


if __name__ == "__main__":
    versions = plan(json.loads(LOCK.read_text()))
    print(json.dumps(versions, indent=2))
    if output := os.environ.get("GITHUB_OUTPUT"):
        pending = []
        for version in versions:
            tag = urllib.parse.quote(version["tag"], safe="")
            release = get_json(f"{RELEASES}/tags/{tag}", missing_ok=True)
            if not complete_release(version, release):
                pending.append(version)
        with open(output, "a") as stream:
            print(f"versions={json.dumps(versions, separators=(',', ':'))}", file=stream)
            print(f"pending={json.dumps(pending, separators=(',', ':'))}", file=stream)
