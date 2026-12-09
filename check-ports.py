#!/usr/bin/env python3
"""Check published ports from the host; Python standard library only."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from healthcheck import check_http, check_vnc


def main():
    parser = argparse.ArgumentParser(description="Check Docker's published noVNC/VNC ports")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--vnc-port", type=int, default=5900)
    parser.add_argument("--web-port", type=int, default=6080)
    args = parser.parse_args()
    try:
        check_http(args.host, args.web_port)
        check_vnc(args.host, args.vnc_port)
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS: published noVNC HTML and VNC protocol ports are reachable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
