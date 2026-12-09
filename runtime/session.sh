#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
pids=()
cleanup() {
    trap - EXIT TERM INT
    if ((${#pids[@]})); then
        kill -TERM "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 0' TERM INT
trap 'status=$?; echo "Desktop startup failed at line $LINENO (status=$status)." >&2' ERR
start() { "$@" & pids+=("$!"); }

# UNIX socket only: neither X11 nor D-Bus needs to be published to the host.
start Xvfb "$DISPLAY" -screen 0 "${SCREEN_SIZE}x24" -nolisten tcp -ac +extension RANDR
for ((attempt=0; attempt<100; attempt++)); do
    if xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then break; fi
    sleep 0.1
done
xdpyinfo -display "$DISPLAY" >/dev/null
xsetroot -solid '#1e293b'
start openbox --sm-disable
start tint2

export GNOME_KEYRING_CONTROL="$XDG_RUNTIME_DIR/keyring"
mkdir -p "$GNOME_KEYRING_CONTROL"
# --unlock must be part of the owning daemon's startup: a second standalone
# --unlock invocation starts another daemon instead of unlocking this one.
gnome-keyring-daemon --foreground --unlock --components=secrets \
    --control-directory="$GNOME_KEYRING_CONTROL" \
    < "$HOME/.config/honghu-container/keyring-password" &
pids+=("$!")
for ((attempt=0; attempt<100; attempt++)); do
    # Query ownership on the bus itself; calling the secrets service here
    # would auto-activate a second daemon while our foreground one starts.
    if [[ $(gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
        --method org.freedesktop.DBus.NameHasOwner org.freedesktop.secrets) == '(true,)' ]]; then break; fi
    sleep 0.1
done
printf '%s' ready | timeout 10s secret-tool store --label='Honghu container startup check' \
    application honghu-container purpose startup
test "$(timeout 10s secret-tool lookup application honghu-container purpose startup)" = ready
secret-tool clear application honghu-container purpose startup
echo 'Persistent Secret Service is unlocked and writable.'

# IBus/libpinyin: Ctrl+Space switches between Chinese and English input.
# A missing IME must not bring down an otherwise usable desktop.
gsettings set org.freedesktop.ibus.general preload-engines "['xkb:us::eng', 'libpinyin']" || true
gsettings set org.freedesktop.ibus.general.hotkey triggers "['<Control>space']" || true
ibus-daemon --daemonize --xim --replace || true
for ((attempt=0; attempt<30; attempt++)); do
    if ibus engine libpinyin >/dev/null 2>&1; then break; fi
    sleep 0.2
done

start x11vnc -display "$DISPLAY" -rfbport 5900 -rfbauth "$XDG_RUNTIME_DIR/vnc.pass" \
    -forever -shared -repeat -noxdamage -xkb -o /dev/stdout
start websockify --web=/usr/share/novnc 6080 127.0.0.1:5900
start /usr/local/lib/honghu/app-loop.sh
echo "Honghu desktop starting: ${SCREEN_SIZE}; noVNC=:6080; VNC=:5900"

# If the display, window manager, panel, secret service, VNC, proxy or app loop
# fails, terminate the session so Docker's restart policy can recover it.
set +e
wait -n "${pids[@]}"
status=$?
echo "A desktop service exited (status=$status); restarting the container session." >&2
exit 1
