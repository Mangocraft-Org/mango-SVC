"""Publish verified build artifacts, then record the versions players can download."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from latest import LOCK, REPOSITORY, SERIES, complete_release, filenames


def gh(*args, **kwargs):
    return subprocess.run(["gh", "release", *args, "--repo", REPOSITORY], text=True, **kwargs)


def release_info(tag):
    result = gh("view", tag, "--json", "isDraft,assets", capture_output=True)
    if result.returncode == 0:
        return json.loads(result.stdout)
    if result.stderr.strip() == "release not found":
        return None
    raise RuntimeError(result.stderr.strip())


def publish(version, artifact_dir):
    tag = version["tag"]
    existing = release_info(tag)
    if complete_release(version, existing):
        return True
    if existing and not existing["isDraft"]:
        raise RuntimeError(f"Published release {tag} is missing its JAR or checksum")

    jar_name, checksum_name = filenames(version)
    jar = artifact_dir / jar_name
    if not jar.is_file():
        return False
    checksum = artifact_dir / checksum_name
    checksum.write_text(f"{hashlib.sha256(jar.read_bytes()).hexdigest()}  {jar.name}\n")

    games = " / ".join(version["games"])
    if not existing:
        notes = (
            f"适用 Minecraft {games} 的 Fabric 客户端。将 JAR 放入 `mods`，替换已有的 Simple Voice Chat。\n\n"
            f"基于 henkelmax 的 [Simple Voice Chat {version['version']}]"
            f"(https://modrinth.com/mod/simple-voice-chat/version/{version['modrinth_id']})。"
            "包含 MangoCraft 主备语音线路。\n\n下载页：https://mangocraft-org.github.io/mango-SVC/"
        )
        gh("create", tag, "--draft", "--target", os.environ["GITHUB_SHA"],
           "--title", f"MangoCraft SVC {version['version']} · Fabric", "--notes", notes, check=True)
    gh("upload", tag, str(jar), str(checksum), "--clobber", check=True)
    latest = "true" if version["series"] == SERIES[-1] else "false"
    gh("edit", tag, "--draft=false", f"--latest={latest}", check=True)
    if not complete_release(version, release_info(tag)):
        raise RuntimeError(f"Published assets for {tag} could not be verified")
    return True


def main():
    artifact_dir = Path(sys.argv[1])
    locked = json.loads(LOCK.read_text())
    failed = False
    for version in json.loads(os.environ["UPSTREAM_VERSIONS"]):
        try:
            if publish(version, artifact_dir):
                locked[version["series"]] = version
        except (RuntimeError, subprocess.CalledProcessError) as error:
            print(f"Publication failed for {version['version']}: {error}", file=sys.stderr)
            failed = True
    LOCK.write_text(json.dumps(locked, indent=2, sort_keys=True) + "\n")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
