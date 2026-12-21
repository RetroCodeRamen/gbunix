#!/usr/bin/env python3
"""Inject deterministic PS/2 keys through the local QEMU monitor socket.

Uses a Unix-domain monitor path only. Does not open a network connection.
"""
import socket
import sys
import time


def serial_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def wait_for(path, needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if needle in serial_text(path):
            return True
        time.sleep(0.05)
    return False


def connect_monitor(path, timeout):
    deadline = time.time() + timeout
    last_err = None
    while time.time() < deadline:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(path)
            sock.settimeout(2.0)
            try:
                sock.recv(4096)
            except socket.timeout:
                pass
            return sock
        except OSError as err:
            last_err = err
            sock.close()
            time.sleep(0.05)
    raise SystemExit("monitor socket not ready: %s" % last_err)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: inject-keys.py MONITOR_SOCKET SERIAL_LOG")

    monitor, serial = sys.argv[1], sys.argv[2]
    if not wait_for(serial, "kbd: wait", 10.0):
        raise SystemExit("kernel did not reach keyboard wait")

    sock = connect_monitor(monitor, 4.0)
    try:
        for key in ("a", "b"):
            sock.sendall(("sendkey %s\n" % key).encode("ascii"))
            time.sleep(0.15)
    finally:
        sock.close()

    if not wait_for(serial, "kbd: ab", 6.0):
        raise SystemExit("kernel did not accept injected keys")


if __name__ == "__main__":
    main()
