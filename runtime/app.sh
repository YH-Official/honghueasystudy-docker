#!/usr/bin/env bash
set -Eeuo pipefail
# Upstream uses relative ./public paths; its working directory is significant.
cd /opt/honghu/resources/app
exec '/opt/honghu/鸿鹄易学' --no-sandbox --disable-setuid-sandbox \
    --disable-gpu --password-store=gnome-libsecret "$@"
