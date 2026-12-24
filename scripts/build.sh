#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
lock=${1:-"$root/upstream.json"}
metadata=$(python3 - "$lock" "$root/scripts" <<'PY'
import json
import re
import sys

sys.path.insert(0, sys.argv[2])
from latest import numbers, patch_files, series_for, version_parts

with open(sys.argv[1]) as stream:
    data = json.load(stream)
if "commit" not in data:
    data = data[max(data, key=numbers)]
commit = data["commit"]
version = data["version"]
parts = version_parts(version)
if not re.fullmatch(r"[a-f0-9]{40}", commit) or not parts:
    raise SystemExit("Invalid upstream commit or version")
print(commit, version, *(path.name for path in patch_files(series_for(parts[1]))))
PY
)
read -r commit version common_patch connection_patch <<< "$metadata"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl --fail --silent --show-error --location --retry 3 --max-time 120 \
    "https://codeload.github.com/henkelmax/simple-voice-chat/tar.gz/$commit" \
    --output "$work/upstream.tar.gz"
mkdir "$work/source"
tar -xzf "$work/upstream.tar.gz" --strip-components=1 -C "$work/source"

cd "$work/source"
grep -Fxq "mod_version=$version" gradle.properties
git apply --check "$root/patches/$common_patch" "$root/patches/$connection_patch"
git apply "$root/patches/$common_patch" "$root/patches/$connection_patch"
./gradlew :fabric:build --configure-on-demand --console=plain \
    -Porg.gradle.java.installations.fromEnv=JAVA_HOME_21_X64,JAVA_HOME_21_ARM64

mkdir -p "$root/dist"
artifact="$root/dist/mango-svc-fabric-$version.jar"
cp "fabric/build/libs/voicechat-fabric-$version.jar" "$artifact"
printf 'Built %s\n' "$artifact"
