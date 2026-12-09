#!/usr/bin/env bash
set -Eeuo pipefail
app_pid=''
stop_app() {
    if [[ -n $app_pid ]]; then
        kill -TERM -- "-$app_pid" 2>/dev/null || true
    fi
}
trap stop_app EXIT
trap 'exit 0' TERM INT
while true; do
    # Keep one process group for Electron and any application-owned browsers.
    setsid /usr/local/bin/honghu-app &
    app_pid=$!
    printf '%s\n' "$app_pid" > "$XDG_RUNTIME_DIR/app.pid"
    set +e
    wait "$app_pid"
    status=$?
    set -e
    stop_app
    rm -f "$XDG_RUNTIME_DIR/app.pid"
    app_pid=''
    if ((status != 0)); then exit "$status"; fi
    sleep 2
done
