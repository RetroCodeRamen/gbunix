#!/bin/sh
# Focused QEMU regression for fast floppy mode (C-036): files written in one
# session are there after shutdown, reboot and Ctrl+Alt+Del. After a power cut
# the last saved copy and a warning appear. A full, write-protected, missing,
# exchanged or failing floppy is reported, stops the shutdown, and leaves the
# last saved copy and the system area as they were.
# Works on copies of the image under x86/build. No physical disk, no network.
# QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
QEMU=${QEMU_REAL:-qemu-system-i386}

[ -f "$BUILD/gbunix.img" ] || { echo "missing image: $BUILD/gbunix.img" >&2; exit 1; }
command -v "$QEMU" >/dev/null 2>&1 || { echo "missing emulator: $QEMU" >&2; exit 1; }

python3 - "$BUILD" "$QEMU" <<'PY'
import atexit, pathlib, shutil, socket, struct, subprocess, sys, time

sys.stdout.reconfigure(line_buffering=True)

build = pathlib.Path(sys.argv[1])
qemu = sys.argv[2]
SEC = 512
FLAG = 900 * SEC                 # dirty flag
SLOT = (936 * SEC, 1908 * SEC)   # the two saved copies
PROMPT = "/home> "
LOADED = "store: saved files loaded\n"
UNCLEAN = "store: TanuX was not shut down; unsaved changes are lost\n"
SAVED = "store: files saved\n"
KEPT = "store: the last saved copy is kept\n"
KEYS = {" ": "spc", "/": "slash", ".": "dot", ">": "shift-dot", "=": "equal",
        "-": "minus"}

base = bytearray((build / "gbunix.img").read_bytes())
if any(base[FLAG:]):
    raise SystemExit("the built image has data in the save area")
base[884 * SEC + 1] = 0x5A       # test-only: QEMU power-off works
base = bytes(base)

IMG = build / "persist.img"
SAVE = build / "persist-copy.img"
OTHER = build / "persist-other.img"


def dirty():
    return struct.unpack_from("<I", IMG.read_bytes(), FLAG + 4)[0]


def slot_seqs():
    data = IMG.read_bytes()
    return [struct.unpack_from("<I", data, at + 8)[0] for at in SLOT]


class Boot:
    count = 0

    def __init__(self, label, drive=None):
        Boot.count += 1
        self.label = label
        self.log = build / ("persist-%d-serial.log" % Boot.count)
        self.log.unlink(missing_ok=True)
        self.mon_path = build / "persist.mon"
        self.mon_path.unlink(missing_ok=True)
        self.seen = 0
        self.proc = subprocess.Popen(
            [qemu, "-machine", "pc", "-cpu", "pentium", "-m", "32",
             "-drive", drive or "file=%s,format=raw,if=floppy" % IMG,
             "-boot", "a", "-display", "none",
             "-serial", "file:%s" % self.log,
             "-monitor", "unix:%s,server,nowait" % self.mon_path,
             "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04"],
            stdout=open(build / "persist-qemu.log", "ab"),
            stderr=subprocess.STDOUT)
        atexit.register(self.cut)
        deadline = time.time() + 5
        while True:
            self.mon = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                self.mon.connect(str(self.mon_path))
                break
            except OSError:
                self.mon.close()
                if time.time() > deadline:
                    self.fail("no monitor")
                time.sleep(0.05)
        self.start()

    def fail(self, why):
        sys.stderr.write(self.text())
        raise SystemExit("persist: %s: %s" % (self.label, why))

    def text(self):
        try:
            return self.log.read_text("utf-8", "replace").replace("\r", "")
        except FileNotFoundError:
            return ""

    def wait(self, needle, timeout=10.0):
        """Wait for NEEDLE after what was seen; return the text up to it."""
        deadline = time.time() + timeout
        while True:
            text = self.text()
            at = text.find(needle, self.seen)
            if at >= 0:
                got = text[self.seen:at + len(needle)]
                self.seen = at + len(needle)
                return got
            if time.time() > deadline:
                self.fail("missing %r" % needle)
            time.sleep(0.05)

    def start(self):
        """From the splash to the prompt; keeps the boot messages."""
        self.wait("TanuX splash: waiting for key")
        self.key("spc")
        self.boot = self.wait("G-Shell ready.", 25.0)
        self.wait(PROMPT)

    def monitor(self, line):
        self.mon.sendall((line + "\n").encode("ascii"))
        time.sleep(0.08)

    def key(self, name):
        self.monitor("sendkey %s 30" % name)

    def type(self, line):
        for ch in line:
            self.key("shift-" + ch.lower() if ch.isupper() else KEYS.get(ch, ch))
        self.key("ret")

    def run(self, line, want=None, timeout=15.0):
        """Run LINE; return its output and compare it with WANT."""
        self.type(line)
        self.wait("\n> " + line + "\n")
        out = self.wait(PROMPT, timeout)[:-len(PROMPT)]
        if want is not None and out.strip("\n") != want:
            self.fail("%r printed %r, not %r" % (line, out, want))
        return out

    def booted(self, *needles, banned=()):
        for needle in needles:
            if needle not in self.boot:
                self.fail("boot messages lack %r" % needle)
        for needle in banned:
            if needle in self.boot:
                self.fail("boot messages have %r" % needle)

    def refused(self, why):
        """shutdown must fail for reason WHY and leave everything running."""
        out = self.run("shutdown", timeout=40.0)
        for needle in ("store: not saved: " + why + "\n", KEPT,
                       "power: shutdown stopped\n", "Shutdown denied\n"):
            if needle not in out:
                self.fail("refused shutdown lacks %r: %r" % (needle, out))
        self.run("echo alive", "alive")

    def shutdown(self):
        self.type("shutdown")
        self.wait(SAVED, 40.0)
        self.wait("power: shutdown hooks done")
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.fail("still running after shutdown")

    def cut(self):
        """Pull the plug."""
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        self.mon.close()


def system_area_ok():
    if IMG.read_bytes()[:FLAG] != base[:FLAG]:
        raise SystemExit("persist: a save changed the system area")


IMG.write_bytes(base)

# 1. First session: nothing saved yet, then a clean shutdown.
b = Boot("first save")
b.booted("store: no saved files\n", banned=(LOADED, UNCLEAN))
b.run("echo keep one > /home/a", "")
if dirty() != 1:
    b.fail("the first change did not set the dirty flag")
b.run("mkdir /home/d", "")
b.run("echo inner > /home/d/in", "")
b.run("copy /MANUAL.TXT /home/man")
b.run("rm /motd.txt", "")
b.run("rename /usr/local loc", "")
b.shutdown()
system_area_ok()
if dirty() != 0 or slot_seqs() != [1, 0]:
    raise SystemExit("persist: flag or copies wrong after the first save")
print("PASS: shutdown writes the files and clears the flag")

# 2. They are back. Then the power goes.
b = Boot("load")
b.booted(LOADED, banned=(UNCLEAN,))
b.run("cat /home/a", "keep one")
b.run("cat /home/d/in", "inner")
b.run("cmp /MANUAL.TXT /home/man", "Files are identical")
b.run("cat /motd.txt", "open failed")
b.run("ls -l /usr/loc", "bin/")
b.run("echo changed > /home/a", "")
b.run("echo lost > /home/b", "")
b.cut()
print("PASS: the next start loads files, folders, removals and renames")

# 3. The last clean copy and the warning; reboot saves too.
b = Boot("after power cut")
b.booted(LOADED, UNCLEAN)
b.run("cat /home/a", "keep one")
b.run("cat /home/b", "open failed")
b.run("echo two > /home/a", "")
b.type("reboot")
b.wait(SAVED, 40.0)
b.start()
b.booted(LOADED, banned=(UNCLEAN,))
b.run("cat /home/a", "two")
if slot_seqs() != [1, 2]:
    b.fail("the second save did not use the other copy")
print("PASS: power cut keeps the last copy and warns; reboot saves")

# 4. Live mode says that it is not there. Ctrl+Alt+Del saves.
b.run("echo mode=live > /etc/store.conf", "")
b.run("store", "mode live is not available yet\nmode fast")
b.key("ctrl-alt-delete")
b.wait(SAVED, 40.0)
b.start()
b.booted(LOADED, "store: live mode is not available yet; using fast\n")
b.run("restore /etc/store.conf", "")
b.shutdown()
system_area_ok()
print("PASS: Ctrl+Alt+Del saves; mode=live is reported as not available")

# 5. A write error in the middle of a save. Sequence 4 is in the second slot,
# so the next save goes to the first.
if slot_seqs() != [3, 4]:
    raise SystemExit("persist: unexpected copies %r" % slot_seqs())
shutil.copyfile(IMG, SAVE)
b = Boot("write error",
         "if=floppy,format=raw,file.driver=blkdebug,file.image.driver=file,"
         "file.image.filename=%s,file.inject-error.0.event=none,"
         "file.inject-error.0.iotype=write,file.inject-error.0.sector=940"
         % IMG)
b.booted(LOADED)
b.run("echo bad > /home/a", "")
b.refused("the floppy could not be read or written")
b.cut()
system_area_ok()
b = Boot("after write error")
b.booted(LOADED, UNCLEAN)
b.run("cat /home/a", "two")
b.cut()
print("PASS: a write error stops the shutdown and keeps the last copy")

# 6. Write-protected: told at the first change and at shutdown.
shutil.copyfile(SAVE, IMG)
b = Boot("write-protected", "file=%s,format=raw,if=floppy,readonly=on" % IMG)
b.booted(LOADED)
out = b.run("echo bad > /home/a")
if "store: changes stay in RAM: the floppy is write-protected\n" not in out:
    b.fail("no warning at the first change: %r" % out)
b.run("cat /home/a", "bad")
b.refused("the floppy is write-protected")
b.cut()
if IMG.read_bytes() != SAVE.read_bytes():
    raise SystemExit("persist: the write-protected image changed")
print("PASS: write-protected floppy")

# 7. No floppy, then the wrong one, then the right one again.
OTHER.write_bytes(base)
b = Boot("missing floppy")
b.run("echo three > /home/a", "")
b.monitor("eject -f floppy0")
b.refused("there is no floppy in the drive")
b.monitor("change floppy0 %s raw" % OTHER)
b.refused("this is not the floppy TanuX started from")
if OTHER.read_bytes() != base:
    b.fail("the wrong floppy was written")
b.monitor("change floppy0 %s raw" % IMG)
b.shutdown()
system_area_ok()
print("PASS: missing and exchanged floppy; the save works once it is back")

# 8. Too many files. Deleting some makes the save work.
b = Boot("floppy full")
b.booted(LOADED, banned=(UNCLEAN,))
b.run("cat /home/a", "three")
b.run("ovfill disk", "disk ready", 40.0)
copies = [IMG.read_bytes()[at:at + 972 * SEC] for at in SLOT]
b.refused("the floppy is full; delete some files")
if copies != [IMG.read_bytes()[at:at + 972 * SEC] for at in SLOT]:
    b.fail("a full floppy changed a saved copy")
b.run("rm /home/big", "")
b.run("echo four > /home/a", "")
b.shutdown()
print("PASS: full floppy")

# 9. The newest copy goes bad on the disk: the older one is used.
data = bytearray(IMG.read_bytes())
seqs = slot_seqs()
data[SLOT[seqs.index(max(seqs))] + SEC + 50] ^= 0xFF
IMG.write_bytes(data)
b = Boot("damaged copy")
b.booted("store: a saved copy is damaged; the other one was loaded\n")
b.run("cat /home/a", "three")
b.cut()
print("PASS: a damaged copy falls back to the other one")

# 10. Both headers are garbage. TanuX says so and starts empty; the next save
# must work, and it must not start with the first copy.
data = bytearray(IMG.read_bytes())
for at in SLOT:
    data[at:at + SEC] = b"\xff" * SEC
IMG.write_bytes(data)
b = Boot("damaged headers")
b.booted("store: the saved files are damaged and were not loaded\n",
         banned=(LOADED,))
b.run("cat /home/a", "open failed")
b.run("echo five > /home/a", "")
b.shutdown()
if IMG.read_bytes()[SLOT[0]:SLOT[1]] != data[SLOT[0]:SLOT[1]]:
    raise SystemExit("persist: the first damaged copy was replaced")
b = Boot("after damaged headers")
b.booted("store: a saved copy is damaged; the other one was loaded\n",
         banned=(UNCLEAN,))
b.run("cat /home/a", "five")
b.cut()
system_area_ok()
print("PASS: damaged headers are reported and saving works again")

for path in (IMG, SAVE, OTHER):
    path.unlink()
print("PASS: TanuX PC fast floppy mode")
PY
