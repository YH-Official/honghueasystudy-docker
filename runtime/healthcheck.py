#!/usr/bin/env python3
"""Check the X display, app window (including tray-hidden), VNC and noVNC."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import urllib.request


def recv_exact(connection, size):
    data = bytearray()
    while len(data) < size:
        block = connection.recv(size - len(data))
        if not block:
            raise ConnectionError(f"Connection closed after {len(data)}/{size} bytes")
        data.extend(block)
    return bytes(data)


def check_vnc(host="127.0.0.1", port=5900):
    with socket.create_connection((host, port), timeout=5) as connection:
        greeting = recv_exact(connection, 12)
        if greeting != b"RFB 003.008\n":
            raise RuntimeError(f"Unexpected VNC protocol greeting: {greeting!r}")


def check_http(host="127.0.0.1", port=6080):
    # Do not send loopback health probes through an inherited HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://{host}:{port}/vnc.html", timeout=5) as response:
        if response.status != 200 or b"noVNC" not in response.read():
            raise RuntimeError("noVNC HTML is unavailable")


def check_app():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp/honghu-runtime"))
    pid = int((runtime / "app.pid").read_text().strip())
    if pid <= 1 or not Path(f"/proc/{pid}").exists():
        raise RuntimeError("Electron main process is missing")
    subprocess.run(["xdpyinfo"], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=5)
    # Tray/minimized windows are legitimate; requiring visibility would mark
    # the container unhealthy every time the user minimized the app.
    subprocess.run(["xdotool", "search", "--pid", str(pid)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def main():
    try:
        check_app()
        check_vnc()
        check_http()
    except Exception as error:
        print(f"Unhealthy: {error}", file=sys.stderr)
        return 1
    print("Healthy: Electron window, X11, VNC and noVNC")
    return 0


if __name__ == "__main__":
    sys.exit(main())
