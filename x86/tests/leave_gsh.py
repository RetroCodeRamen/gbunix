#!/usr/bin/env python3
"""Leave boot G-Shell so retained kernel-shell tests can inject commands.

If G-Shell started, type exit and wait for the kernel shell. If G-Shell
never started (missing image or disabled ramdisk), wait for the kernel
shell fallback. Uses a Unix-domain monitor socket only.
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


def wait_for_any(path, needles, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        blob = serial_text(path)
        for needle in needles:
            if needle in blob:
                return needle
        time.sleep(0.05)
    return None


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


def sendkey(sock, key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)


def dismiss_splash(monitor, serial):
    """Send one key so the real-mode splash can continue to the kernel."""
    if wait_for_any(serial, ("TanuX splash: continue",), 0.2):
        return
    if wait_for_any(serial, ("TanuX splash: waiting for key",), 8.0) is None:
        raise SystemExit("splash did not wait for a key")
    sock = connect_monitor(monitor, 4.0)
    try:
        sendkey(sock, "spc")
    finally:
        sock.close()
    if wait_for_any(serial, ("TanuX splash: continue",), 4.0) is None:
        raise SystemExit("splash did not continue after key")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: leave_gsh.py MONITOR_SOCKET SERIAL_LOG")
    monitor, serial = sys.argv[1], sys.argv[2]
    dismiss_splash(monitor, serial)
    seen = wait_for_any(serial, ("G-Shell ready.", "shell: ready"), 22.0)
    if seen is None:
        raise SystemExit("neither G-Shell nor kernel shell became ready")
    if seen == "shell: ready":
        if wait_for_any(serial, ("tanux> ",), 4.0) is None:
            raise SystemExit("kernel shell prompt missing after fallback")
        return
    if wait_for_any(serial, ("/usr/bin> ",), 6.0) is None:
        raise SystemExit("G-Shell prompt missing")
    if "G-Shell  /usr/bin>" in serial_text(serial):
        raise SystemExit("G-Shell prompt still contains the old title-bar label")
    sock = connect_monitor(monitor, 4.0)
    try:
        for ch in "exit":
            sendkey(sock, ch)
        sendkey(sock, "ret")
    finally:
        sock.close()
    if wait_for_any(serial, ("G-Shell closed.",), 6.0) is None:
        raise SystemExit("G-Shell did not close after exit")
    if wait_for_any(serial, ("shell: ready",), 6.0) is None:
        raise SystemExit("kernel shell did not start after G-Shell exit")
    if wait_for_any(serial, ("tanux> ",), 4.0) is None:
        raise SystemExit("kernel shell prompt missing after G-Shell exit")


if __name__ == "__main__":
    main()
