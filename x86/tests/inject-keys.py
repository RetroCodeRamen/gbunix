#!/usr/bin/env python3
"""Inject shell commands through the local QEMU monitor socket.

Uses a Unix-domain monitor path only. Does not open a network connection.
Verifies prompt, editing, and command output on the serial transcript.
"""
import socket
import os
import sys
import time

sys.dont_write_bytecode = True
from gsh_expect import find_prompt, ls_names, prompt_dirs, shown_dir

# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE = "PC " + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "MILESTONE")).read().strip() + " experimental"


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


def dismiss_splash(monitor, serial):
    """Send one key so the real-mode splash can continue to the kernel."""
    if wait_for(serial, "TanuX splash: continue", 0.2):
        return
    if not wait_for(serial, "TanuX splash: waiting for key", 8.0):
        raise SystemExit("splash did not wait for a key")
    sock = connect_monitor(monitor, 4.0)
    try:
        sendkey(sock, "spc")
    finally:
        sock.close()
    require(serial, "TanuX splash: continue", 4.0, "splash-continue")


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


# C-052: the prompt is the current directory. G-Shell starts in /home.
START_PROMPT = "\n/home> "
GSH_PROMPT_OLD = "G-Shell  /"

# C-006b: a fresh G-Shell `ls /` shows only these names. Packed programs
# appear only under /usr/bin.
ROOT_NAMES = ("home/", "usr/", "etc/", "boot/", "MANUAL.TXT", "README.TXT", "motd.txt")


def require_root_listing(blob, label, extra=()):
    """ls / must list the root names and no packed program."""
    names = ls_names(blob, label)
    allowed = set(ROOT_NAMES) | set(extra)
    stray = [name for name in names if name not in allowed]
    if stray:
        raise SystemExit("%s listed non-root names %r: %r" % (label, stray, blob))
    for name in ("home/", "usr/", "etc/", "boot/", "MANUAL.TXT", "README.TXT"):
        if name not in names:
            raise SystemExit("%s missed %r: %r" % (label, name, blob))


def serial_len(path):
    return len(serial_text(path))


def text_after(path, offset):
    return serial_text(path)[offset:]


def wait_after(path, offset, needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if needle in text_after(path, offset):
            return True
        time.sleep(0.05)
    return False


def require_after(serial, offset, needle, timeout, label):
    if not wait_after(serial, offset, needle, timeout):
        raise SystemExit("missing after %s: %r" % (label, needle))


def output_after_reprint(serial, cmd, until_prompt=False):
    blob = serial_text(serial)
    marker = "> " + cmd + "\n"
    found = blob.rfind(marker)
    if found < 0:
        return None
    rest = blob[found + len(marker):]
    if until_prompt:
        ends = []
        prompt_at = find_prompt(rest)
        closed_at = rest.find("G-Shell closed.")
        if prompt_at >= 0:
            ends.append(prompt_at)
        if closed_at >= 0:
            ends.append(closed_at)
        if ends:
            rest = rest[:min(ends)]
    return rest


def require_after_reprint(serial, cmd, needle, timeout, label, until_prompt=True):
    deadline = time.time() + timeout
    while time.time() < deadline:
        rest = output_after_reprint(serial, cmd, until_prompt=until_prompt)
        if rest is not None and needle in rest:
            return
        time.sleep(0.05)
    raise SystemExit("missing after %s: %r" % (label, needle))


def require_prompt_after(serial, cmd, cwd, timeout, label):
    """The next prompt after CMD's reprint must show directory CWD."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        rest = output_after_reprint(serial, cmd)
        dirs = prompt_dirs(rest) if rest is not None else []
        if dirs:
            if dirs[0] != shown_dir(cwd):
                raise SystemExit("%s: prompt shows %r, not %r" % (label, dirs[0], shown_dir(cwd)))
            return
        time.sleep(0.05)
    raise SystemExit("missing after %s: prompt for %r" % (label, cwd))


def find_reprint_line(blob, cmd, start=0):
    """Find G-Shell's `> cmd` reprint. `/home> cmd` also ends with that text."""
    marker = "> " + cmd + "\n"
    pos = start
    while True:
        found = blob.find(marker, pos)
        if found < 0:
            return -1
        if found == 0 or blob[found - 1] == "\n":
            return found
        pos = found + 1


def command_slices(session, cmd):
    """Return output after each G-Shell reprint of CMD, up to the next prompt."""
    marker = "> " + cmd + "\n"
    slices = []
    start = 0
    while True:
        found = find_reprint_line(session, cmd, start)
        if found < 0:
            break
        rest = session[found + len(marker):]
        ends = []
        prompt_at = find_prompt(rest)
        closed_at = rest.find("G-Shell closed.")
        if prompt_at >= 0:
            ends.append(prompt_at)
        if closed_at >= 0:
            ends.append(closed_at)
        end = min(ends) if ends else len(rest)
        slices.append(rest[:end])
        start = found + len(marker)
    return slices


def verify_gsh_serial(serial_path, motd_path):
    """Prove G-Shell command results from post-command serial text only.

    The boot syscall demo already writes motd.txt, and readline echoes
    typed commands, so a whole-log search can pass when cat or echo fail.
    """
    blob = serial_text(serial_path)
    ready = blob.find("G-Shell ready.")
    if ready < 0:
        raise SystemExit("G-Shell ready banner missing")
    session = blob[ready:]
    motd = open(motd_path, "r", encoding="utf-8", newline="").read()
    motd_lines = [line for line in motd.splitlines() if line]

    ls_slices = command_slices(session, "ls")
    if len(ls_slices) < 4:
        raise SystemExit("gsh did not reprint ls at /home, /, after rm and after restore")
    # C-009c: G-Shell starts in /home, which is empty at boot.
    if ls_names(ls_slices[0]):
        raise SystemExit("ls at the /home start directory was not empty: %r" % ls_slices[0])
    if "cd failed" in "".join(command_slices(session, "cd /")):
        raise SystemExit("cd / failed")
    require_root_listing(ls_slices[1], "ls at /")
    if "motd.txt" not in ls_names(ls_slices[1]):
        raise SystemExit("ls at / missed motd.txt")

    cat_slices = command_slices(session, "cat motd.txt")
    if not cat_slices:
        raise SystemExit("gsh did not reprint cat motd.txt")
    for line in motd_lines:
        if line not in cat_slices[0]:
            raise SystemExit("cat motd.txt output after the command missed %r" % line)
    if "open failed" in cat_slices[0]:
        raise SystemExit("cat motd.txt reported open failed")

    echo_slices = command_slices(session, "/usr/bin/echo child-echo")
    if not echo_slices:
        raise SystemExit("gsh did not reprint /usr/bin/echo child-echo")
    echo_lines = echo_slices[0].splitlines()
    if "child-echo" not in echo_lines:
        raise SystemExit("/usr/bin/echo child-echo did not print child-echo as its own line")
    if "Command not found" in echo_slices[0]:
        raise SystemExit("/usr/bin/echo child-echo was not found")

    chello_slices = command_slices(session, "chello")
    if not chello_slices:
        raise SystemExit("gsh did not reprint chello")
    if "Hello from C!" not in chello_slices[0]:
        raise SystemExit("chello output after the command missed Hello from C!")

    unknown_slices = command_slices(session, "nosuchcmd")
    if not unknown_slices:
        raise SystemExit("gsh did not reprint nosuchcmd")
    if "Command not found" not in unknown_slices[0]:
        raise SystemExit("unknown command output after the command missed Command not found")

    rm_slices = command_slices(session, "rm motd.txt")
    if not rm_slices:
        raise SystemExit("gsh did not reprint rm motd.txt")
    if "rm failed" in rm_slices[0]:
        raise SystemExit("rm motd.txt still failed after the writable overlay")

    if "motd.txt" in ls_names(ls_slices[2]):
        raise SystemExit("motd.txt still listed after overlay whiteout")
    if "README.TXT" not in ls_names(ls_slices[2]):
        raise SystemExit("ls after rm lost remaining ramdisk names")
    require_root_listing(ls_slices[2], "ls / after rm")

    restore_slices = command_slices(session, "restore motd.txt")
    if not restore_slices:
        raise SystemExit("gsh did not reprint restore motd.txt")
    if "restore failed" in restore_slices[0] or "failed" in restore_slices[0]:
        raise SystemExit("restore motd.txt reported failure")
    if "motd.txt" not in ls_names(ls_slices[3]):
        raise SystemExit("motd.txt missing after restore")

    # One prompt at the start and after ls in /home, then / from cd / on.
    dirs = prompt_dirs(session)
    if dirs[:2] != ["/home", "/home"] or len(dirs) < 4 or set(dirs[3:]) != {"/"}:
        raise SystemExit("G-Shell prompts do not follow the directory: %r" % dirs)
    if GSH_PROMPT_OLD in blob:
        raise SystemExit("G-Shell prompt still contains the old title-bar label")
    if "G-Shell closed." not in session:
        raise SystemExit("G-Shell closed. missing after exit")
    if "gsh: fallback to kernel shell" not in blob[blob.find("G-Shell closed."):]:
        raise SystemExit("kernel shell fallback missing after G-Shell exit")
    print("PASS: post-command G-Shell /home start, ls / without programs, cat, child echo/chello, unknown, rm, exit")


def leave_boot_gsh(monitor, serial):
    if wait_for(serial, "shell: ready", 0.2) and "G-Shell ready." not in serial_text(serial):
        return
    if not wait_for(serial, "G-Shell ready.", 22.0):
        if wait_for(serial, "shell: ready", 2.0):
            return
        raise SystemExit("kernel did not reach G-Shell or fallback shell")
    if not wait_for(serial, START_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing")
    sock = connect_monitor(monitor, 4.0)
    try:
        run_line(sock, "exit")
    finally:
        sock.close()
    require(serial, "G-Shell closed.", 6.0, "gsh-exit")
    require(serial, "shell: ready", 6.0, "ksh-after-gsh")


def run_gsh_command(sock, serial, cmd, needles, timeout, label, cwd="/"):
    offset = serial_len(serial)
    run_line(sock, cmd)
    require_after(serial, offset, "> " + cmd + "\n", timeout, label + "-echo")
    for needle in needles:
        require_after_reprint(serial, cmd, needle, timeout, label)
    require_prompt_after(serial, cmd, cwd, timeout, label + "-prompt")
    return offset


def run_gsh_session(monitor, serial, motd_path):
    motd = open(motd_path, "r", encoding="utf-8", newline="").read()
    motd_lines = [line for line in motd.splitlines() if line]
    dismiss_splash(monitor, serial)
    if not wait_for(serial, "gsh: boot PID 2", 18.0):
        raise SystemExit("kernel did not start G-Shell as PID 2")
    if not wait_for(serial, "G-Shell ready.", 8.0):
        raise SystemExit("G-Shell ready banner missing")
    if not wait_for(serial, START_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing")
    if GSH_PROMPT_OLD in serial_text(serial):
        raise SystemExit("G-Shell prompt still contains the old title-bar label")
    sock = connect_monitor(monitor, 4.0)
    try:
        # C-009c: G-Shell starts in the empty /home.
        run_gsh_command(sock, serial, "ls", (), 4.0, "gsh-ls-home", cwd="/home")
        home_ls = output_after_reprint(serial, "ls", until_prompt=True)
        if home_ls is None or ls_names(home_ls):
            raise SystemExit("ls at the /home start directory was not empty: %r" % home_ls)
        run_gsh_command(sock, serial, "cd /", (), 4.0, "gsh-cd-root")
        run_gsh_command(sock, serial, "ls", ("motd.txt", "README.TXT"), 4.0, "gsh-ls")
        require_root_listing(output_after_reprint(serial, "ls", until_prompt=True), "gsh ls at /")
        cat_needles = tuple(motd_lines) if motd_lines else ("Welcome to TanuX PC.",)
        run_gsh_command(sock, serial, "cat motd.txt", cat_needles, 4.0, "gsh-cat")
        # Packed echo is a child. The gsh builtin echo would not spawn it.
        # Match the program output as its own line so typed/echoed input
        # cannot satisfy the check.
        echo_offset = serial_len(serial)
        run_line(sock, "/usr/bin/echo child-echo")
        require_after(serial, echo_offset, "> /usr/bin/echo child-echo\n", 6.0, "gsh-echo-reprint")
        deadline = time.time() + 6.0
        while time.time() < deadline:
            rest = output_after_reprint(serial, "/usr/bin/echo child-echo", until_prompt=True)
            if rest is not None and "child-echo" in rest.splitlines():
                break
            time.sleep(0.05)
        else:
            raise SystemExit("missing after gsh-echo-child: own-line child-echo")
        require_prompt_after(serial, "/usr/bin/echo child-echo", "/", 6.0, "gsh-echo-prompt")
        run_gsh_command(sock, serial, "chello", ("Hello from C!",), 6.0, "gsh-chello-child")
        run_gsh_command(sock, serial, "nosuchcmd", ("Command not found",), 4.0, "gsh-unknown")
        run_gsh_command(sock, serial, "rm motd.txt", (), 4.0, "gsh-rm")
        ls_after = serial_len(serial)
        run_line(sock, "ls")
        require_after(serial, ls_after, "> ls\n", 4.0, "gsh-ls-after-rm-echo")
        require_prompt_after(serial, "ls", "/", 4.0, "gsh-ls-after-rm")
        rest = ls_names(output_after_reprint(serial, "ls", until_prompt=True), "ls after rm")
        if "motd.txt" in rest:
            raise SystemExit("motd.txt still listed after overlay whiteout")
        if "README.TXT" not in rest:
            raise SystemExit("ls after rm lost remaining ramdisk names")
        run_gsh_command(sock, serial, "restore motd.txt", (), 4.0, "gsh-restore")
        run_gsh_command(sock, serial, "ls", ("motd.txt",), 4.0, "gsh-ls-after-restore")
        exit_offset = serial_len(serial)
        run_line(sock, "exit")
        require_after(serial, exit_offset, "G-Shell closed.", 6.0, "gsh-closed")
        require_after(serial, exit_offset, "gsh: fallback to kernel shell", 6.0, "gsh-fallback")
        require_after(serial, exit_offset, "shell: ready", 6.0, "ksh-ready")
        require_after(serial, exit_offset, "tanux> ", 4.0, "ksh-prompt")
        version_offset = serial_len(serial)
        run_line(sock, "version")
        require_after(serial, version_offset, PC_VERSION_LINE, 4.0, "version")
        verify_gsh_serial(serial, motd_path)
        print("PASS: G-Shell prompt, ls, cat, child echo/chello, unknown, rm, exit")
    finally:
        sock.close()


def slice_has_line(blob, line):
    return line in blob.splitlines()


def run_dirs_command(sock, serial, cmd, timeout, label, cwd=None):
    """Run CMD. The next prompt must show CWD (default: unchanged)."""
    offset = serial_len(serial)
    if cwd is None:
        cwd = run_dirs_command.cwd
    run_line(sock, cmd)
    require_after(serial, offset, "\n> " + cmd + "\n", timeout, label + "-echo")
    require_prompt_after(serial, cmd, cwd, timeout, label + "-prompt")
    run_dirs_command.cwd = cwd
    return output_after_reprint(serial, cmd, until_prompt=True)


run_dirs_command.cwd = "/home"


def run_dirs_session(monitor, serial, motd_path):
    motd = open(motd_path, "r", encoding="utf-8", newline="").read()
    motd_lines = [line for line in motd.splitlines() if line]
    dismiss_splash(monitor, serial)
    if not wait_for(serial, "gsh: boot PID 2", 18.0):
        raise SystemExit("kernel did not start G-Shell as PID 2")
    if not wait_for(serial, "G-Shell ready.", 8.0):
        raise SystemExit("G-Shell ready banner missing")
    if not wait_for(serial, START_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing")
    if GSH_PROMPT_OLD in serial_text(serial):
        raise SystemExit("G-Shell prompt still contains the old title-bar label")
    sock = connect_monitor(monitor, 4.0)
    try:
        # C-009c: G-Shell starts in /home, which is empty at boot.
        pwd0 = run_dirs_command(sock, serial, "pwd", 4.0, "dirs-pwd-start")
        if pwd0 is None or not slice_has_line(pwd0, "/home"):
            raise SystemExit("pwd at boot did not print /home: %r" % pwd0)
        ls0 = run_dirs_command(sock, serial, "ls", 4.0, "dirs-ls-start")
        if ls0 is None or ls_names(ls0):
            raise SystemExit("default ls in /home was not empty: %r" % ls0)
        # C-006b: / shows directories and root files, never programs.
        cd_root = run_dirs_command(sock, serial, "cd /", 4.0, "dirs-cd-root", cwd="/")
        if cd_root is None or "cd failed" in cd_root:
            raise SystemExit("cd / failed")
        ls_root = run_dirs_command(sock, serial, "ls", 4.0, "dirs-ls-root")
        require_root_listing(ls_root, "ls at /")
        if "motd.txt" not in ls_names(ls_root):
            raise SystemExit("ls at / missed motd.txt: %r" % ls_root)
        ls_slash = run_dirs_command(sock, serial, "ls /", 4.0, "dirs-ls-slash")
        require_root_listing(ls_slash, "ls /")
        ls_usr_bin = run_dirs_command(sock, serial, "ls /usr/bin", 8.0, "dirs-ls-usr-bin-abs")
        usr_bin_names = ls_names(ls_usr_bin, "ls /usr/bin")
        if not {"chello", "gsh", "cat"} <= set(usr_bin_names):
            raise SystemExit("ls /usr/bin missed packed programs: %r" % ls_usr_bin)
        if "motd.txt" in usr_bin_names:
            raise SystemExit("ls /usr/bin listed factory motd.txt")
        cd_etc = run_dirs_command(sock, serial, "cd /etc", 4.0, "dirs-cd-etc", cwd="/etc")
        if cd_etc is None or "cd failed" in cd_etc:
            raise SystemExit("cd /etc failed")
        pwd_etc = run_dirs_command(sock, serial, "pwd", 4.0, "dirs-pwd-etc")
        if pwd_etc is None or not slice_has_line(pwd_etc, "/etc"):
            raise SystemExit("pwd after cd /etc did not print /etc: %r" % pwd_etc)
        ls_etc = run_dirs_command(sock, serial, "ls", 4.0, "dirs-ls-etc")
        if ls_etc is None or sorted(ls_names(ls_etc)) != ["input.conf", "screen.conf", "store.conf"]:
            raise SystemExit("ls in /etc did not list exactly the three .conf files: %r" % ls_etc)
        # Bare cd goes to /home (gsh.c B_CD).
        cd_bare = run_dirs_command(sock, serial, "cd", 4.0, "dirs-cd-bare", cwd="/home")
        if cd_bare is None or "cd failed" in cd_bare:
            raise SystemExit("cd with no argument failed")
        pwd_home = run_dirs_command(sock, serial, "pwd", 4.0, "dirs-pwd-home")
        if pwd_home is None or not slice_has_line(pwd_home, "/home"):
            raise SystemExit("pwd after bare cd did not print /home: %r" % pwd_home)
        # C-006b: programs live only in /usr/bin, so /echo names no file.
        for cmd, want in (("/echo x", "Command not found"), ("status", "2"),
                          ("/usr/bin/echo x", "x")):
            out = run_dirs_command(sock, serial, cmd, 6.0, "dirs-alias " + cmd)
            if out is None or out.splitlines() != [want]:
                raise SystemExit("%s did not print exactly %r: %r" % (cmd, want, out))
        ls_home = run_dirs_command(sock, serial, "ls /home", 4.0, "dirs-ls-home")
        if ls_home is None:
            raise SystemExit("ls /home was not reprinted")
        if "ls failed" in ls_home:
            raise SystemExit("ls /home failed")
        if ls_names(ls_home, "ls /home"):
            raise SystemExit("ls /home was not empty")
        cat_home = run_dirs_command(sock, serial, "cat motd.txt", 4.0, "dirs-cat-home")
        if cat_home is None or "open failed" not in cat_home:
            raise SystemExit("cat motd.txt from /home did not report open failed")
        cat_abs = run_dirs_command(sock, serial, "cat /motd.txt", 6.0, "dirs-cat-abs")
        if cat_abs is None:
            raise SystemExit("cat /motd.txt was not reprinted")
        for line in motd_lines:
            if line not in cat_abs:
                raise SystemExit("cat /motd.txt missed %r" % line)
        if "open failed" in cat_abs:
            raise SystemExit("cat /motd.txt reported open failed")
        child_rel = run_dirs_command(sock, serial, "/usr/bin/cat motd.txt", 6.0, "dirs-child-rel")
        if child_rel is None:
            raise SystemExit("/usr/bin/cat motd.txt was not reprinted")
        for line in motd_lines:
            if line in child_rel:
                raise SystemExit("child cat motd.txt from /home still printed the motd")
        child_abs = run_dirs_command(sock, serial, "/usr/bin/cat /motd.txt", 6.0, "dirs-child-abs")
        if child_abs is None:
            raise SystemExit("/usr/bin/cat /motd.txt was not reprinted")
        for line in motd_lines:
            if line not in child_abs:
                raise SystemExit("child cat /motd.txt missed %r" % line)
        run_dirs_command(sock, serial, "cd /usr/bin", 4.0, "dirs-cd-usr-bin", cwd="/usr/bin")
        pwd_bin = run_dirs_command(sock, serial, "pwd", 4.0, "dirs-pwd-usr-bin")
        if pwd_bin is None or not slice_has_line(pwd_bin, "/usr/bin"):
            raise SystemExit("pwd after cd /usr/bin did not print /usr/bin")
        ls_bin = run_dirs_command(sock, serial, "ls", 4.0, "dirs-ls-usr-bin")
        bin_names = ls_names(ls_bin, "ls in /usr/bin")
        if "chello" not in bin_names or "gsh" not in bin_names:
            raise SystemExit("ls in /usr/bin missed chello or gsh")
        if "motd.txt" in bin_names:
            raise SystemExit("ls in /usr/bin listed factory motd.txt")
        chello = run_dirs_command(sock, serial, "chello", 6.0, "dirs-chello")
        if chello is None or "Hello from C!" not in chello:
            raise SystemExit("chello from /usr/bin missed Hello from C!")
        cd_nope = run_dirs_command(sock, serial, "cd /nope", 4.0, "dirs-cd-nope")
        if cd_nope is None or "cd failed" not in cd_nope:
            raise SystemExit("cd /nope did not fail")
        pwd_stay = run_dirs_command(sock, serial, "pwd", 4.0, "dirs-pwd-stay")
        if pwd_stay is None or not slice_has_line(pwd_stay, "/usr/bin"):
            raise SystemExit("pwd changed after failed cd /nope")
        mk = run_dirs_command(sock, serial, "mkdir x", 4.0, "dirs-mkdir")
        if mk is None or "mkdir failed" in mk or "fs: read-only filesystem" in mk:
            raise SystemExit("mkdir x failed on the writable overlay")
        ls_x = run_dirs_command(sock, serial, "ls", 4.0, "dirs-ls-mkdir")
        if "x/" not in ls_names(ls_x, "ls after mkdir x"):
            raise SystemExit("ls after mkdir x missed x/")
        rd = run_dirs_command(sock, serial, "rmdir x", 4.0, "dirs-rmdir")
        if rd is None or "rmdir failed" in rd:
            raise SystemExit("rmdir x failed")
        # C-052: 28 path characters fit the 37-cell title. A longer path
        # shows "..." and its last 25 characters.
        run_dirs_command(sock, serial, "cd /usr/local/bin", 4.0, "dirs-prompt-14",
                         cwd="/usr/local/bin")
        run_dirs_command(sock, serial, "cd", 4.0, "dirs-prompt-home", cwd="/home")
        outer = "/home/abcdefghijk"
        for tail in ("lmnopqrstu", "lmnopqrstuv"):
            deep = outer + "/" + tail
            for step, cwd in (("mkdir " + outer, "/home"), ("mkdir " + deep, "/home"),
                              ("cd " + deep, deep), ("cd /home", "/home"),
                              ("rmdir " + deep, "/home"), ("rmdir " + outer, "/home")):
                out = run_dirs_command(sock, serial, step, 4.0,
                                       "dirs-prompt-%d %s" % (len(deep), step), cwd=cwd)
                if out:
                    raise SystemExit("%s failed: %r" % (step, out))
        exit_offset = serial_len(serial)
        run_line(sock, "exit")
        require_after(serial, exit_offset, "G-Shell closed.", 6.0, "dirs-closed")
        require_after(serial, exit_offset, "gsh: fallback to kernel shell", 6.0, "dirs-fallback")
        require_after(serial, exit_offset, "shell: ready", 6.0, "dirs-ksh-ready")
        require_after(serial, exit_offset, "tanux> ", 4.0, "dirs-ksh-prompt")
        ls_off = serial_len(serial)
        run_line(sock, "ls")
        require_after(serial, ls_off, "motd.txt ", 4.0, "dirs-ksh-ls-motd")
        require_after(serial, ls_off, "chello ", 4.0, "dirs-ksh-ls-chello")
        ver_off = serial_len(serial)
        run_line(sock, "version")
        require_after(serial, ver_off, PC_VERSION_LINE, 4.0, "dirs-version")
        print("PASS: directory CWD path listing, inheritance, mkdir/rmdir, fallback")
    finally:
        sock.close()


def verify_dirs_serial(serial_path, motd_path):
    blob = serial_text(serial_path)
    ready = blob.find("G-Shell ready.")
    if ready < 0:
        raise SystemExit("G-Shell ready banner missing")
    session = blob[ready:]
    motd = open(motd_path, "r", encoding="utf-8", newline="").read()
    motd_lines = [line for line in motd.splitlines() if line]

    def last_slice(cmd):
        slices = command_slices(session, cmd)
        if not slices:
            raise SystemExit("gsh did not reprint %s" % cmd)
        return slices[-1]

    pwd_slices = command_slices(session, "pwd")
    if len(pwd_slices) < 3:
        raise SystemExit("expected pwd at start, in /etc and after bare cd")
    if not slice_has_line(pwd_slices[0], "/home"):
        raise SystemExit("first pwd missed the /home start directory")
    if not slice_has_line(pwd_slices[1], "/etc"):
        raise SystemExit("pwd after cd /etc missed /etc")
    if not slice_has_line(pwd_slices[2], "/home"):
        raise SystemExit("pwd after bare cd missed /home")
    ls_slices = command_slices(session, "ls")
    if len(ls_slices) < 4:
        raise SystemExit("expected ls in /home, /, /etc and /usr/bin")
    if ls_names(ls_slices[0]):
        raise SystemExit("default ls in /home was not empty")
    require_root_listing(ls_slices[1], "ls at /")
    if sorted(ls_names(ls_slices[2])) != ["input.conf", "screen.conf", "store.conf"]:
        raise SystemExit("ls in /etc did not list exactly the three .conf files")
    if not {"chello", "gsh"} <= set(ls_names(ls_slices[3], "ls in /usr/bin")):
        raise SystemExit("/usr/bin ls missed chello or gsh")
    require_root_listing(last_slice("ls /"), "ls /")
    if "chello" not in ls_names(last_slice("ls /usr/bin"), "ls /usr/bin"):
        raise SystemExit("ls /usr/bin missed chello")
    if "cd failed" in last_slice("cd"):
        raise SystemExit("bare cd failed")
    if last_slice("/echo x").splitlines() != ["Command not found"]:
        raise SystemExit("/echo x did not print exactly Command not found")
    if "open failed" not in last_slice("cat motd.txt"):
        raise SystemExit("cat motd.txt from /home missed open failed")
    cat_abs = last_slice("cat /motd.txt")
    for line in motd_lines:
        if line not in cat_abs:
            raise SystemExit("cat /motd.txt missed %r" % line)
    child_rel = last_slice("/usr/bin/cat motd.txt")
    for line in motd_lines:
        if line in child_rel:
            raise SystemExit("child cat motd.txt inherited the wrong CWD")
    child_abs = last_slice("/usr/bin/cat /motd.txt")
    for line in motd_lines:
        if line not in child_abs:
            raise SystemExit("child cat /motd.txt missed %r" % line)
    if "Hello from C!" not in last_slice("chello"):
        raise SystemExit("chello missed Hello from C!")
    if "cd failed" not in last_slice("cd /nope"):
        raise SystemExit("cd /nope missed cd failed")
    if "mkdir failed" in last_slice("mkdir x") or "fs: read-only filesystem" in last_slice("mkdir x"):
        raise SystemExit("mkdir x failed on the writable overlay")
    if "x/" not in ls_names(last_slice("ls"), "ls after mkdir x"):
        raise SystemExit("ls after mkdir x missed x/")
    if "rmdir failed" in last_slice("rmdir x"):
        raise SystemExit("rmdir x failed")
    dirs = set(prompt_dirs(session))
    for want in ("/home", "/", "/etc", "/usr/bin", "/usr/local/bin",
                 "/home/abcdefghijk/lmnopqrstu",
                 "...e/abcdefghijk/lmnopqrstuv"):
        if want not in dirs:
            raise SystemExit("G-Shell prompt %r missing" % (want + "> "))
    if GSH_PROMPT_OLD in blob:
        raise SystemExit("G-Shell prompt still contains the old title-bar label")
    if "G-Shell closed." not in session:
        raise SystemExit("G-Shell closed. missing after exit")
    fallback = blob.find("gsh: fallback to kernel shell")
    if fallback < 0:
        raise SystemExit("kernel shell fallback missing")
    after = blob[fallback:]
    if "motd.txt " not in after or "chello " not in after:
        raise SystemExit("kernel ls after fallback missed packed names")
    print("PASS: post-command directory and CWD serial checks (/home start, ls / without programs, /etc, bare cd)")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "verify-gsh":
        verify_gsh_serial(sys.argv[2], sys.argv[3])
        return
    if len(sys.argv) == 4 and sys.argv[1] == "verify-dirs":
        verify_dirs_serial(sys.argv[2], sys.argv[3])
        return
    if len(sys.argv) not in (3, 5):
        raise SystemExit("usage: inject-keys.py MONITOR_SOCKET SERIAL_LOG [gsh|dirs MOTD_PATH]")

    monitor, serial = sys.argv[1], sys.argv[2]
    if len(sys.argv) == 5:
        if sys.argv[3] == "gsh":
            run_gsh_session(monitor, serial, sys.argv[4])
            return
        if sys.argv[3] == "dirs":
            run_dirs_session(monitor, serial, sys.argv[4])
            return
        raise SystemExit("unknown inject mode %r" % sys.argv[3])

    dismiss_splash(monitor, serial)
    leave_boot_gsh(monitor, serial)
    if not wait_for(serial, "shell: ready", 12.0):
        raise SystemExit("kernel did not reach interactive shell")
    if not wait_for(serial, "tanux> ", 4.0):
        raise SystemExit("kernel did not show shell prompt")

    sock = connect_monitor(monitor, 4.0)
    try:
        # help
        run_line(sock, "help")
        require(serial, "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0, "help")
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
        require(serial, PC_VERSION_LINE, 4.0, "version")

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
        require(serial, "tanux> clear\n\ntanux> help\ncommands: help echo clear mem uptime version ls cat run gsh reboot shutdown\ntanux> ", 4.0, "help-again")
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
        if rows[:3] != [b"tanux> help", b"commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", b"tanux>"] or any(rows[3:]):
            raise SystemExit("VGA clear/help/prompt mismatch: %r" % rows[:4])
        print("PASS: VGA text memory clear/help/prompt")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
