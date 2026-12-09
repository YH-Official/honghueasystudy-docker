#!/usr/bin/env python3
"""Run inside the container: authenticated RFB, pixels, keyboard, mouse, WS."""
import base64
import hashlib
import os
from pathlib import Path
import selectors
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from Cryptodome.Cipher import DES  # Ubuntu's python3-pycryptodome namespace.
except ImportError:
    from Crypto.Cipher import DES

from healthcheck import check_app, check_http, recv_exact


def command(*args):
    return subprocess.check_output(args, text=True, timeout=10).strip()


def read_password():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp/honghu-runtime"))
    return (runtime / "vnc.password").read_bytes()


def authenticate(connection, password):
    if recv_exact(connection, 12) != b"RFB 003.008\n":
        raise RuntimeError("RFB 3.8 is required")
    connection.sendall(b"RFB 003.008\n")
    count = recv_exact(connection, 1)[0]
    types = recv_exact(connection, count)
    if 2 not in types or 1 in types:
        raise RuntimeError(f"VNC password authentication is not enforced: {list(types)}")
    connection.sendall(b"\x02")
    challenge = recv_exact(connection, 16)
    key = bytes(int(f"{byte:08b}"[::-1], 2) for byte in password.ljust(8, b"\0")[:8])
    connection.sendall(DES.new(key, DES.MODE_ECB).encrypt(challenge))
    if recv_exact(connection, 4) != b"\0\0\0\0":
        raise RuntimeError("VNC password authentication failed")
    connection.sendall(b"\x01")  # Shared session; do not disconnect the user.
    width, height, _, name_size = struct.unpack(">HH16sI", recv_exact(connection, 24))
    name = recv_exact(connection, name_size).decode("utf-8", errors="replace")
    print(f"PASS VNC authentication: {width}x{height}, {name}")
    return width, height


def check_pixels(connection, width, height):
    pixel_format = struct.pack(">BBBBHHHBBB3x", 32, 24, 0, 1, 255, 255, 255, 16, 8, 0)
    connection.sendall(b"\0\0\0\0" + pixel_format)
    connection.sendall(struct.pack(">BBHi", 2, 0, 1, 0))  # Raw encoding only.
    connection.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, min(width, 64), min(height, 64)))
    for _ in range(20):
        kind = recv_exact(connection, 1)[0]
        if kind == 2:  # Bell
            continue
        if kind == 3:  # Clipboard
            size = struct.unpack(">3xI", recv_exact(connection, 7))[0]
            recv_exact(connection, size)
            continue
        if kind != 0:
            raise RuntimeError(f"Unexpected RFB server message {kind}")
        rectangles = struct.unpack(">xH", recv_exact(connection, 3))[0]
        total = 0
        for _ in range(rectangles):
            _, _, rect_width, rect_height, encoding = struct.unpack(">HHHHi", recv_exact(connection, 12))
            if encoding != 0:
                raise RuntimeError(f"Unexpected framebuffer encoding {encoding}")
            size = rect_width * rect_height * 4
            recv_exact(connection, size)
            total += size
        if total:
            print(f"PASS framebuffer: {total} bytes of pixels received")
            return
    raise RuntimeError("No framebuffer pixels received")


def check_input(connection):
    original_pointer = dict(line.split("=", 1) for line in command(
        "xdotool", "getmouselocation", "--shell").splitlines())
    try:
        original_window = command("xdotool", "getactivewindow")
    except subprocess.CalledProcessError:
        original_window = None
    observer = subprocess.Popen(
        ["stdbuf", "-oL", "xev", "-name", "Honghu-VNC-input-test", "-event", "keyboard"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        window = command("xdotool", "search", "--sync", "--name", "^Honghu-VNC-input-test$").splitlines()[0]
        command("xdotool", "windowactivate", "--sync", window)
        geometry = dict(line.split("=", 1) for line in command(
            "xdotool", "getwindowgeometry", "--shell", window).splitlines())
        x, y = int(geometry["X"]) + 40, int(geometry["Y"]) + 60
        connection.sendall(struct.pack(">BBHH", 5, 0, x, y))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            pointer = dict(line.split("=", 1) for line in command(
                "xdotool", "getmouselocation", "--shell").splitlines())
            if int(pointer["X"]) == x and int(pointer["Y"]) == y:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("VNC pointer did not reach the X desktop")
        print("PASS mouse: RFB pointer event reached X11")
        connection.sendall(struct.pack(">BBHI", 4, 1, 0, 0x61))
        connection.sendall(struct.pack(">BBHI", 4, 0, 0, 0x61))
        output = bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(observer.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if selector.select(timeout=0.2):
                    chunk = os.read(observer.stdout.fileno(), 4096)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if b"keysym 0x61, a" in output:
                        print("PASS keyboard: RFB key event reached the isolated X11 test window")
                        return
        raise RuntimeError("VNC keyboard event did not reach X11")
    finally:
        observer.terminate()
        try:
            observer.wait(timeout=3)
        except subprocess.TimeoutExpired:
            observer.kill()
            observer.wait()
        command("xdotool", "mousemove", original_pointer["X"], original_pointer["Y"])
        if original_window:
            subprocess.run(["xdotool", "windowactivate", original_window],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def check_websocket(host="127.0.0.1", port=6080):
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        f"GET /websockify HTTP/1.1\r\nHost: {host}:{port}\r\n"
        "Upgrade: websocket\r\nConnection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
        "Sec-WebSocket-Protocol: binary\r\n\r\n"
    )
    with socket.create_connection((host, port), timeout=5) as connection:
        connection.sendall(request.encode("ascii"))
        # Read exactly through the header so no websocket payload is discarded.
        header = bytearray()
        while not header.endswith(b"\r\n\r\n"):
            header.extend(recv_exact(connection, 1))
            if len(header) > 16384:
                raise RuntimeError("Oversized websocket HTTP header")
        expected = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest())
        if b" 101 " not in header.split(b"\r\n", 1)[0] or expected.lower() not in bytes(header).lower():
            raise RuntimeError("noVNC websocket upgrade failed")
        greeting = bytearray()
        while len(greeting) < 12:
            first, second = recv_exact(connection, 2)
            size = second & 127
            if size == 126:
                size = struct.unpack(">H", recv_exact(connection, 2))[0]
            elif size == 127:
                size = struct.unpack(">Q", recv_exact(connection, 8))[0]
            if first & 15 not in (0, 2) or second & 128 or size > 65536:
                raise RuntimeError("Unexpected websocket frame")
            greeting.extend(recv_exact(connection, size))
        if greeting[:12] != b"RFB 003.008\n":
            raise RuntimeError("noVNC websocket did not forward the VNC greeting")
    print("PASS noVNC websocket: HTTP 101 and forwarded RFB greeting")


def main():
    try:
        check_app()
        check_http()
        check_websocket()
        with socket.create_connection(("127.0.0.1", 5900), timeout=10) as connection:
            width, height = authenticate(connection, read_password())
            check_pixels(connection, width, height)
            check_input(connection)
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS all container desktop checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
