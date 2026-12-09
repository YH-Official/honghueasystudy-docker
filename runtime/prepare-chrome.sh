#!/usr/bin/env bash
set -Eeuo pipefail
# Match upstream initChrome's writable runtime path. Preparing this directory
# before Electron starts avoids its first-run app.relaunch() process handoff.
chrome_root="$HOME/.config/鸿鹄易学/bin/chrome"
chrome_path="$chrome_root/chrome/chrome"
if [[ -f $chrome_path ]]; then
    chmod 755 "$chrome_path"
    exit 0
fi
if [[ -e $chrome_root/chrome ]]; then
    echo "Incomplete Chrome directory: $chrome_root/chrome. Stop the container and remove that directory before retrying." >&2
    exit 1
fi
mkdir -p "$chrome_root"
staging=$(mktemp -d "$chrome_root/.extract-XXXXXXXX")
trap 'rm -rf -- "$staging"' EXIT
unzip -q /opt/honghu/resources/bin/chrome/chrome.zip -d "$staging"
source_path=$(find "$staging" -type f -name chrome -print -quit)
if [[ -z $source_path ]]; then
    echo 'Bundled Chrome archive contains no Linux chrome executable.' >&2
    exit 1
fi
chmod 755 "$source_path"
for name in chrome_crashpad_handler chrome-sandbox chrome-wrapper; do
    if [[ -f $(dirname "$source_path")/$name ]]; then
        chmod 755 "$(dirname "$source_path")/$name"
    fi
done
mv -- "$(dirname "$source_path")" "$chrome_root/chrome"
echo 'Bundled Chrome prepared in persistent user data.'
