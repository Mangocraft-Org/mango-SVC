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
SERIES = ("26.1", "26.2", "26.3")
MODRINTH = "https://api.modrinth.com/v2/project/9eGKb6K1/version"
UPSTREAM = "https://api.github.com/repos/henkelmax/simple-voice-chat"
REPOSITORY = "Mangocraft-Org/mango-SVC"
REPOSITORY_URL = f"https://github.com/{REPOSITORY}"
RELEASES = f"https://api.github.com/repos/{REPOSITORY}/releases"
MOD_VERSION = re.compile(r"fabric-(\d+\.\d+\.\d+)\+(\d+\.\d+(?:\.\d+)?)")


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


def candidates(versions):
    latest = {}
    for item in versions:
        match = MOD_VERSION.fullmatch(item["version_number"])
        if not match or item["version_type"] not in ("release", "beta"):
            continue
        mod, game = match.groups()
        series = ".".join(game.split(".")[:2])
        if series not in SERIES or game not in item["game_versions"]:
            continue
        published = datetime.fromisoformat(item["date_published"].replace("Z", "+00:00"))
        key = (numbers(mod), numbers(game), published)
        if series not in latest or key > latest[series][0]:
            latest[series] = (key, {
                "version": f"{mod}+{game}",
                "minecraft": game,
                "games": sorted((v for v in item["game_versions"] if re.fullmatch(rf"{re.escape(series)}(?:\.\d+)?", v)), key=numbers),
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
    commits = get_json(f"{UPSTREAM}/commits", sha=version["series"], until=published.isoformat(timespec="seconds"), per_page=1)
    if not commits:
        raise SystemExit(f"No upstream commit found for {version['version']}")
    commit = commits[0]["sha"]
    data = get_json(f"{UPSTREAM}/contents/gradle.properties", ref=commit)
    properties = dict(re.findall(r"^([a-z_]+)\s*=\s*(\S+)\s*$", base64.b64decode(data["content"]).decode(), re.M))
    if properties.get("mod_version") != version["version"] or properties.get("minecraft_version") != version["minecraft"]:
        raise SystemExit(f"Version {version['version']} does not match gradle.properties at {commit}")
    return {**version, "commit": commit, "java": int(properties["java_version"])}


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
        connection_patch = "voice-connection-26.1.patch" if series == "26.1" else "voice-connection.patch"
        digest = hashlib.sha256()
        for path in (ROOT / "patches/mangocraft-voice.patch", ROOT / "patches" / connection_patch, ROOT / "scripts/build.sh"):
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
