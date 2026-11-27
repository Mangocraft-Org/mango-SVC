#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
lock=${1:-"$root/upstream.json"}
metadata=$(python3 - "$lock" <<'PY'
import json
import re
import sys

with open(sys.argv[1]) as stream:
    data = json.load(stream)
if "commit" not in data:
    data = data[max(data, key=lambda value: tuple(map(int, value.split("."))))]
commit = data["commit"]
version = data["version"]
if not re.fullmatch(r"[a-f0-9]{40}", commit) or not re.fullmatch(r"\d+\.\d+\.\d+\+\d+(?:\.\d+)+", version):
    raise SystemExit("Invalid upstream commit or version")
print(commit, version)
PY
)
read -r commit version <<< "$metadata"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl --fail --silent --show-error --location --retry 3 --max-time 120 \
    "https://codeload.github.com/henkelmax/simple-voice-chat/tar.gz/$commit" \
    --output "$work/upstream.tar.gz"
mkdir "$work/source"
tar -xzf "$work/upstream.tar.gz" --strip-components=1 -C "$work/source"

cd "$work/source"
grep -Fxq "mod_version=$version" gradle.properties
connection_patch="$root/patches/voice-connection.patch"
if [[ "$version" == *+26.1 || "$version" == *+26.1.* ]]; then
    connection_patch="$root/patches/voice-connection-26.1.patch"
fi
git apply --check "$root/patches/mangocraft-voice.patch" "$connection_patch"
git apply "$root/patches/mangocraft-voice.patch" "$connection_patch"
./gradlew :fabric:build --configure-on-demand --console=plain

mkdir -p "$root/dist"
artifact="$root/dist/mango-svc-fabric-$version.jar"
cp "fabric/build/libs/voicechat-fabric-$version.jar" "$artifact"
printf 'Built %s\n' "$artifact"
