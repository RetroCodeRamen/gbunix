#!/usr/bin/env python3
"""Inject shell commands through the local QEMU monitor socket.

Uses a Unix-domain monitor path only. Does not open a network connection.
Verifies prompt, editing, and command output on the serial transcript.
"""
import socket
import os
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


def sendkey(sock, key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)


def type_text(sock, text):
    for ch in text:
        if ch == " ":
            sendkey(sock, "spc")
        elif ch == "\n":
            sendkey(sock, "ret")
        elif "a" <= ch <= "z":
            sendkey(sock, ch)
        elif "A" <= ch <= "Z":
            sendkey(sock, "shift-%s" % ch.lower())
        elif ch == "-":
            sendkey(sock, "minus")
        elif ch == "=":
            sendkey(sock, "equal")
        elif ch == "/":
            sendkey(sock, "slash")
        elif ch == ".":
            sendkey(sock, "dot")
        elif "0" <= ch <= "9":
            sendkey(sock, ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)


def run_line(sock, text):
    type_text(sock, text)
    sendkey(sock, "ret")


def require(serial, needle, timeout, label):
    if not wait_for(serial, needle, timeout):
        raise SystemExit("missing after %s: %r" % (label, needle))


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: inject-keys.py MONITOR_SOCKET SERIAL_LOG")

    monitor, serial = sys.argv[1], sys.argv[2]
    if not wait_for(serial, "shell: ready", 12.0):
        raise SystemExit("kernel did not reach interactive shell")
    if not wait_for(serial, "tanux> ", 4.0):
        raise SystemExit("kernel did not show shell prompt")

    sock = connect_monitor(monitor, 4.0)
    try:
        # help
        run_line(sock, "help")
        require(serial, "commands: help echo clear mem uptime version", 4.0, "help")
        require(serial, "tanux> ", 2.0, "prompt-after-help")

        # echo
        run_line(sock, "echo hello p2c")
        require(serial, "\nhello p2c\n", 4.0, "echo")

        # mem
        run_line(sock, "mem")
        require(serial, "mem: e820 entries ", 4.0, "mem-e820")
        require(serial, "mem: map available", 2.0, "mem-map")
        require(serial, "mem: free_pages ", 2.0, "mem-free")
        require(serial, "mem: paging on", 2.0, "mem-paging")
        require(serial, "mem: page_tables ", 2.0, "mem-tables")
        require(serial, "mem: paging_overhead ", 2.0, "mem-overhead")

        # uptime
        run_line(sock, "uptime")
        require(serial, "uptime: ticks ", 4.0, "uptime")
        require(serial, "uint32 wrap", 2.0, "uptime-wrap")

        # version
        run_line(sock, "version")
        require(serial, "TanuX PC P2f", 4.0, "version")

        # unknown
        run_line(sock, "nosuch")
        require(serial, "unknown command", 4.0, "unknown")

        # backspace editing: type "echx", fix to "echo edit-ok"
        type_text(sock, "echx")
        sendkey(sock, "backspace")
        type_text(sock, "o edit-ok")
        sendkey(sock, "ret")
        require(serial, "\nedit-ok\n", 4.0, "edited-echo")

        # uppercase via Shift (US QWERTY)
        type_text(sock, "echo ")
        for ch in "UCASE1":
            sendkey(sock, "shift-%s" % ch.lower() if ch.isalpha() else ch)
        sendkey(sock, "ret")
        require(serial, "\nUCASE1\n", 4.0, "uppercase")

        # Caps Lock toggles letter case, not digits; Shift inverts caps.
        type_text(sock, "echo ")
        sendkey(sock, "caps_lock")
        type_text(sock, "caps1")
        sendkey(sock, "shift-z")
        sendkey(sock, "caps_lock")
        sendkey(sock, "ret")
        require(serial, "\nCAPS1z\n", 4.0, "caps-lock")

        # An overlong line must not execute a valid command suffix.
        type_text(sock, "a" * 74 + "echo discarded")
        sendkey(sock, "ret")
        require(serial, "shell: line too long", 4.0, "overflow")
        if "\ndiscarded\n" in serial_text(serial):
            raise SystemExit("overlong line suffix executed")
        run_line(sock, "echo recovered")
        require(serial, "\nrecovered\n", 4.0, "overflow recovery")

        # clear then confirm prompt returns
        run_line(sock, "clear")
        require(serial, "tanux> clear\n\ntanux> ", 4.0, "prompt-after-clear")

        # second prompt cycle
        run_line(sock, "help")
        require(serial, "tanux> clear\n\ntanux> help\ncommands: help echo clear mem uptime version\ntanux> ", 4.0, "help-again")
        # Read real VGA text memory after clear/help. The top three rows
        # must be a fresh command transcript and prompt, not just serial.
        dump = os.path.join(os.path.dirname(serial), "shell-vga.bin")
        if os.path.exists(dump):
            os.unlink(dump)
        sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % dump).encode("ascii"))
        deadline = time.time() + 3.0
        while time.time() < deadline:
            if os.path.exists(dump) and os.path.getsize(dump) == 4000:
                break
            time.sleep(0.05)
        else:
            raise SystemExit("no VGA text dump from QEMU")
        with open(dump, "rb") as fh:
            text = fh.read()[::2]
        rows = [text[i:i+80].rstrip(b" ") for i in range(0, 2000, 80)]
        if rows[:3] != [b"tanux> help", b"commands: help echo clear mem uptime version", b"tanux>"] or any(rows[3:]):
            raise SystemExit("VGA clear/help/prompt mismatch: %r" % rows[:4])
        print("PASS: VGA text memory clear/help/prompt")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
