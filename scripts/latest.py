"""Resolve the latest published Fabric build to a versioned upstream source snapshot."""

import base64
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path


MODRINTH = "https://api.modrinth.com/v2/project/9eGKb6K1/version"
GITHUB = "https://api.github.com/repos/henkelmax/simple-voice-chat"
LOCK = Path(__file__).resolve().parents[1] / "upstream.json"
RELEASE = re.compile(r"fabric-(\d+\.\d+\.\d+)\+(\d+\.\d+(?:\.\d+)?)")


def get_json(url, **params):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": "Mangocraft-Org/mango-SVC (GitHub Actions)"}
    if url.startswith(GITHUB + "/") and (token := os.environ.get("GH_TOKEN")):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def latest_release(versions):
    candidates = []
    for item in versions:
        match = RELEASE.fullmatch(item["version_number"])
        if not match or item["version_type"] not in ("release", "beta"):
            continue
        mod, game = match.groups()
        if game not in item["game_versions"]:
            continue
        published = datetime.fromisoformat(item["date_published"].replace("Z", "+00:00"))
        key = (tuple(map(int, game.split("."))), tuple(map(int, mod.split("."))), published)
        candidates.append((key, item["id"], mod, game, published))
    if not candidates:
        raise SystemExit("No published Fabric build for a Minecraft release was found on Modrinth")
    _, version_id, mod, game, published = max(candidates)
    return version_id, f"{mod}+{game}", game, published


def resolve(lock):
    version_id, version, game, published = latest_release(
        get_json(MODRINTH, loaders='["fabric"]', include_changelog="false")
    )
    if version_id == lock.get("modrinth_id"):
        return lock
    commits = get_json(GITHUB + "/commits", sha=game, until=published.isoformat(timespec="seconds"), per_page=1)
    if not commits:
        raise SystemExit(f"No upstream commit found for Minecraft {game} at {published.isoformat()}")
    commit = commits[0]["sha"]
    data = get_json(GITHUB + "/contents/gradle.properties", ref=commit)
    properties = dict(re.findall(r"^([a-z_]+)\s*=\s*(\S+)\s*$", base64.b64decode(data["content"]).decode(), re.M))
    if properties.get("mod_version") != version or properties.get("minecraft_version") != game:
        raise SystemExit(f"Version {version} does not match gradle.properties at upstream commit {commit}")
    return {
        "version": version,
        "minecraft": game,
        "modrinth_id": version_id,
        "commit": commit,
        "java": int(properties["java_version"]),
    }


if __name__ == "__main__":
    lock = json.loads(LOCK.read_text())
    version = resolve(lock)
    print(json.dumps(version, indent=2))
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as stream:
            print(f"version={json.dumps(version, separators=(',', ':'))}", file=stream)
            print(f"changed={str(version != lock).lower()}", file=stream)
