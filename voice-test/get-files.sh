#!/bin/sh
# Gets the listening tool (vosk-browser, Apache 2.0) and its small English model, and puts them next to the test page.
# They are big, so they are not in the repo. A file that is not exactly the one we checked is refused.
# Run: sh voice-test/get-files.sh <folder>
set -eu
to=$1; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
curl -fsSL --retry 2 -m 120 -o "$work/tool.tgz" https://registry.npmjs.org/vosk-browser/-/vosk-browser-0.0.8.tgz
curl -fsSL --retry 2 -m 300 -o "$work/model.zip" https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
echo "fd16fc7e64c935d7a79cf07c8f67d84232b6485376a59144af8a234979a9a4b4  $work/tool.tgz" | sha256sum -c -
echo "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498  $work/model.zip" | sha256sum -c -
tar -xzf "$work/tool.tgz" -C "$work" package/dist/vosk.js
unzip -q "$work/model.zip" -d "$work"
mv "$work/vosk-model-small-en-us-0.15" "$work/model"
mkdir -p "$to"
cp "$work/package/dist/vosk.js" "$to/vosk.js"
tar -czf "$to/model.tar.gz" -C "$work" model
