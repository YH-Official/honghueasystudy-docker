#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
source /usr/local/lib/honghu/config.sh
validate_config

if [[ ! -w $HOME ]]; then
    echo '/home/honghu must be writable by UID 10001. Check your volume ownership.' >&2
    exit 1
fi
mkdir -p "$XDG_RUNTIME_DIR" "$HOME/.config/honghu-container" "$HOME/.local/share/keyrings"
chmod 700 "$XDG_RUNTIME_DIR" "$HOME/.config/honghu-container" "$HOME/.local/share/keyrings"
x11vnc -storepasswd "$VNC_PASSWORD" "$XDG_RUNTIME_DIR/vnc.pass" >/dev/null
printf '%s' "$VNC_PASSWORD" > "$XDG_RUNTIME_DIR/vnc.password"
chmod 600 "$XDG_RUNTIME_DIR/vnc.pass" "$XDG_RUNTIME_DIR/vnc.password"
unset VNC_PASSWORD VNC_PASSWORD_FILE

# A headless login has no PAM password; keep a stable, private keyring password
# alongside the persistent home so saved AES keys survive container replacement.
keyring_password_file="$HOME/.config/honghu-container/keyring-password"
if [[ ! -s $keyring_password_file ]]; then
    python3 -c 'import secrets; print(secrets.token_hex(32), end="")' > "$keyring_password_file"
fi
chmod 600 "$keyring_password_file"
/usr/local/lib/honghu/prepare-chrome.sh
# A killed container can leave stale Xvfb sockets in its writable layer.
rm -f /tmp/.X0-lock /tmp/.X11-unix/X0
exec dbus-run-session -- /usr/local/lib/honghu/session.sh
