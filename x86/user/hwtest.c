/* PC self-test. Packed as /usr/bin/hwtest, the PC counterpart of the
 * Game Boy c_sdk/sdcc/hwtest.c: automatic checks, then guided checks,
 * PASS / FAIL / SKIP per check and one summary screen. The full report
 * goes to /home/hwtest.log (saved to the floppy at a clean shutdown).
 *
 * Every PC step that adds a user-visible feature adds its check here:
 * write a function that returns 1 (pass) or 0, use NEED() for each
 * step, and add one run_auto() line in main().
 *
 * Work files live in /home/hwt.d, which is removed at the end. */

#include "gbui.h"
#include "gbunix.h"
#include "gfx.h"
#include "mouse.h" /* unchanged c_sdk/sdcc/mouse.h */
#include "process.h"
#include "stdlib.h"
#include "streams.h"
#include "string.h"
#include "tanux_display.h"
#include "tanux_input.h"
#include "tanux_power.h"
#include "tanux_store.h"
#include "unistd.h"

#define SELF "/usr/bin/hwtest"
#define DIR  "/home/hwt.d"
#define LOG  "/home/hwtest.log"
#define SPARE "/usr/bin/pgwrap.txt" /* factory text nobody needs meanwhile */

#define PASS 1
#define FAIL 2
#define SKIP 3

#define MAX_RESULTS 48u
#define NAME_WIDTH  16u

static const char *names[MAX_RESULTS];
static unsigned char results[MAX_RESULTS];
static unsigned count, passed, failed, skipped;
static char logbuf[6144];
static unsigned loglen;
static unsigned char block[16384];
static char text[1024], want[1024];
static int step; /* number of the NEED() that failed, for the report */

#define NEED(c) do { step++; if (!(c)) return 0; } while (0)

/* ---- output ---- */

static void say(const char *s)
{
    gb_puts(s);
    while (*s && loglen < sizeof logbuf)
        logbuf[loglen++] = *s++;
}

static void say_uint(unsigned v)
{
    char buf[12];
    unsigned n = sizeof buf;

    buf[--n] = 0;
    do {
        buf[--n] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v);
    say(buf + n);
}

static const char *word(unsigned v)
{
    return v == PASS ? "PASS" : v == FAIL ? "FAIL" : "SKIP";
}

/* NOTE explains a SKIP; a FAIL with STEP names the failed step. */
static void result(const char *name, unsigned v, int at, const char *note)
{
    if (count < MAX_RESULTS) {
        names[count] = name;
        results[count++] = (unsigned char)v;
    }
    if (v == PASS)
        passed++;
    else if (v == FAIL)
        failed++;
    else
        skipped++;
    say(word(v));
    say("  ");
    say(name);
    if (v == FAIL && at) {
        say(" (step ");
        say_uint((unsigned)at);
        say(")");
    }
    if (note) {
        say(" (");
        say(note);
        say(")");
    }
    say("\n");
}

static void run_auto(const char *name, int (*check)(void))
{
    int ok;

    step = 0;
    ok = check();
    result(name, ok ? PASS : FAIL, step, 0);
}

/* ---- file helpers ---- */

static int put_file(const char *path, const char *s)
{
    int fd = gb_raw_openwrite(path, 1);
    int n = (int)strlen(s);
    int ok;

    if (fd < 0)
        return 0;
    ok = gb_raw_write(fd, s, (unsigned)n) == n;
    if (gb_raw_close(fd))
        ok = 0;
    return ok;
}

/* Whole small file into text[]; -1 when it does not open or fit. */
static int get_file(const char *path)
{
    int fd = gb_raw_open(path);
    unsigned used = 0;
    int n = 0;

    text[0] = 0;
    if (fd < 0)
        return -1;
    while (used < sizeof text - 1u &&
           (n = gb_raw_read(fd, text + used, sizeof text - 1u - used)) > 0)
        used += (unsigned)n;
    gb_raw_close(fd);
    text[used] = 0;
    return n < 0 || used == sizeof text - 1u ? -1 : (int)used;
}

static int file_is(const char *path, const char *s)
{
    return get_file(path) >= 0 && strcmp(text, s) == 0;
}

static int exists(const char *path)
{
    int fd = gb_raw_open(path);

    if (fd < 0)
        return 0;
    gb_raw_close(fd);
    return 1;
}

static int run(const char *path, const char *args)
{
    int pid = spawn_fg(path, args);

    return pid < 0 ? pid : waitpid(pid);
}

static void cleanup(void)
{
    static const char *const files[] = {
        "a", "b", "bg", "go", "m", "o", "p", "sub/x", 0
    };
    unsigned i;

    if (chdir(DIR) == 0) {
        for (i = 0; files[i]; i++)
            (void)gb_unlink(files[i]);
        (void)gb_rmdir("sub");
    }
    (void)chdir("/home");
    (void)gb_rmdir(DIR);
}

/* ---- automatic checks ---- */

static const char SAMPLE[] = "pear\nfig\nfig\nkiwi 7\n";

/* pg clears the screen, so this check runs before anything is printed. */
static int check_pager(void)
{
    NEED(put_file("a", SAMPLE));
    NEED(put_file("go", "pg a > p\n"));
    NEED(run("/usr/bin/sh", "go") == 0);
    strcpy(want, SAMPLE);
    strcpy(want + strlen(want), "\n");
    NEED(file_is("p", want));
    return 1;
}

static int check_console(void)
{
    NEED(gb_console_size(GB_CONSOLE_COLS) == 80u);
    NEED(gb_console_size(GB_CONSOLE_ROWS) == 25u);
    NEED(gb_console_size(GB_CONSOLE_KEPT) >= 400u); /* scrollback lines */
    /* unknown field: the kept lines, as on the Game Boy */
    NEED(gb_console_size(99) == gb_console_size(GB_CONSOLE_KEPT));
    return 1;
}

static void fill(unsigned seed)
{
    unsigned i;

    for (i = 0; i < sizeof block; i++)
        block[i] = (unsigned char)(i ^ (i >> 8) ^ seed);
}

static int filled(unsigned seed)
{
    unsigned i;

    for (i = 0; i < sizeof block; i++) {
        if (block[i] != (unsigned char)(i ^ (i >> 8) ^ seed))
            return 0;
    }
    return 1;
}

static int zeroed(const unsigned char *p, unsigned n)
{
    while (n--) {
        if (*p++)
            return 0;
    }
    return 1;
}

/* malloc: Game Boy kalloc rules, on the PC's 4,080-byte heap. Uses the
 * whole heap, so it can run only once per process. */
static int check_malloc(void)
{
    unsigned char *a;
    unsigned char *b;
    unsigned char *c;

    NEED(malloc(0) == NULL);
    NEED(malloc(4096) == NULL);
    NEED(malloc(~0u) == NULL);
    a = malloc(1);
    NEED(a != NULL && ((unsigned long)a & 15u) == 0);
    NEED(zeroed(a, 16));
    memset(a, 0xFF, 16);
    b = malloc(17); /* refusals took nothing; 17 rounds up to 32 */
    NEED(b == a + 16 && zeroed(b, 32));
    memset(b, 0xFF, 32);
    NEED(malloc(4080 - 48 + 1) == NULL);
    c = malloc(4080 - 48); /* exactly the rest */
    NEED(c == b + 32 && zeroed(c, 4080 - 48));
    NEED(malloc(1) == NULL);
    return 1;
}

/* Program memory, malloc, then 64 KiB of kernel pages behind a RAM file. */
static int check_memory(void)
{
    unsigned part;
    unsigned at;
    int fd;
    int ok = 1;

    NEED(proc_info(0, PROC_SYS_FREE_BYTES) > 0);
    fill(0x5A);
    NEED(filled(0x5A));
    fill(0xA5);
    NEED(filled(0xA5));
    if (!check_malloc())
        return 0;
    fd = gb_raw_create("m");
    NEED(fd >= 0);
    for (part = 0; part < 4u; part++) {
        fill(part);
        for (at = 0; at < sizeof block; at += 4096u) {
            if (gb_raw_write(fd, block + at, 4096u) != 4096)
                ok = 0;
        }
    }
    if (gb_raw_seek(fd, 0))
        ok = 0;
    for (part = 0; part < 4u; part++) {
        memset(block, 0, sizeof block);
        for (at = 0; at < sizeof block; at += 4096u) {
            if (gb_raw_read(fd, block + at, 4096u) != 4096)
                ok = 0;
        }
        if (!filled(part))
            ok = 0;
    }
    gb_raw_close(fd);
    NEED(ok);
    NEED(gb_unlink("m") == 0);
    return 1;
}

/* Reads every byte; the rotating sum catches a read that changes. */
static int sum_file(int fd, unsigned *sum)
{
    unsigned total = 0;
    int n;
    int i;

    *sum = 0;
    while ((n = gb_raw_read(fd, block, 4096u)) > 0) {
        for (i = 0; i < n; i++)
            *sum = ((*sum << 1) | (*sum >> 31)) + block[i];
        total += (unsigned)n;
    }
    return n < 0 ? -1 : (int)total;
}

/* Every packed program, read twice, straight from the boot image. */
static int check_ramdisk(void)
{
    char path[32];
    char entry[13];
    unsigned sum1;
    unsigned sum2;
    unsigned files = 0;
    int dir;
    int id = 0;
    int len1;
    int len2;
    int fd;

    fd = gb_raw_open("/usr/bin/hello");
    NEED(fd >= 0);
    len1 = gb_raw_read(fd, text, 3);
    gb_raw_close(fd);
    NEED(len1 == 3 && memcmp(text, "GBX", 3) == 0);
    dir = gb_raw_resolve("/usr/bin");
    NEED(dir >= 0);
    while ((id = dir_next(dir, id, entry)) >= 0) {
        id++;
        if (entry[strlen(entry) - 1u] == '/')
            continue;
        strcpy(path, "/usr/bin/");
        strcpy(path + 9, entry);
        fd = gb_raw_open(path);
        NEED(fd >= 0);
        len1 = sum_file(fd, &sum1);
        len2 = gb_raw_seek(fd, 0) ? -1 : sum_file(fd, &sum2);
        gb_raw_close(fd);
        NEED(len1 >= 0 && len1 == len2 && sum1 == sum2);
        files++;
        step -= 2; /* keep the step number independent of the count */
    }
    step += 2;
    NEED(files > 40u);
    return 1;
}

static int check_files(void)
{
    char b[8];
    int fd;
    int ok;

    (void)gb_unlink("a");
    (void)gb_unlink("b");
    NEED(!exists("a"));
    fd = gb_raw_create("a");
    NEED(fd >= 0);
    ok = gb_raw_write(fd, "abcd", 4) == 4 && gb_raw_seek(fd, 2) == 0 &&
         gb_raw_read(fd, b, 8) == 2 && b[0] == 'c' && b[1] == 'd' &&
         gb_raw_read(fd, b, 1) == 0 && gb_raw_end(fd) == 0 &&
         gb_raw_write(fd, "e", 1) == 1;
    gb_raw_close(fd);
    NEED(ok);
    NEED(file_is("a", "abcde"));
    NEED(gb_replace_if("a", "zz", 2, "yy", 2) == -3);
    NEED(gb_replace_if("a", "zz", 2, "abcde", 5) == 0);
    NEED(file_is("a", "zz"));
    NEED(gb_rename("a", "b") == 0);
    NEED(!exists("a") && file_is("b", "zz"));
    NEED(put_file("b", "") && file_is("b", ""));
    NEED(gb_unlink("b") == 0 && !exists("b"));
    /* The kernel knows that there is something to save (C-036). */
    NEED(tanux_store_info(TANUX_STORE_CHANGED) == 1);
    return 1;
}

static int check_restore(void)
{
    char first;
    int ok;

    NEED(get_file(SPARE) > 1);
    first = text[0];
    ok = put_file(SPARE, "~") && file_is(SPARE, "~");
    if (gb_restore(SPARE))
        ok = 0;
    NEED(ok);
    NEED(get_file(SPARE) > 1 && text[0] == first);
    ok = gb_unlink(SPARE) == 0 && !exists(SPARE);
    if (gb_restore(SPARE))
        ok = 0;
    NEED(ok);
    NEED(get_file(SPARE) > 1 && text[0] == first);
    return 1;
}

static int check_dirs(void)
{
    char entry[13];
    int dir;
    int id = 0;
    int seen = 0;

    NEED(mkdir("sub") == 0);
    NEED(put_file("sub/x", "x"));
    dir = gb_raw_resolve(DIR);
    NEED(dir >= 0);
    while ((id = dir_next(dir, id, entry)) >= 0) {
        id++;
        if (strcmp(entry, "sub/") == 0)
            seen = 1;
    }
    NEED(seen);
    NEED(gb_rmdir("sub") != 0); /* not empty */
    NEED(chdir("sub") == 0 && file_is("x", "x"));
    NEED(chdir("nope") != 0 && file_is("x", "x"));
    NEED(chdir("..") == 0 && exists("sub/x"));
    NEED(gb_unlink("sub/x") == 0 && gb_rmdir("sub") == 0);
    NEED(chdir("sub") != 0);
    return 1;
}

/* A child starts in our directory, and its cd does not move us. */
static int check_cwd(void)
{
    NEED(put_file("go", "pwd > " DIR "/o\ncd /\npwd >> " DIR "/o\n"));
    NEED(run("/usr/bin/sh", "go") == 0);
    NEED(file_is(DIR "/o", DIR "\n/\n"));
    NEED(exists("go"));
    return 1;
}

static int check_spawn(void)
{
    int pid;

    NEED(run("/usr/bin/true", "") == 0);
    NEED(run("/usr/bin/false", "") == 1);
    NEED(run("/usr/bin/cat", "/nope") == 2);
    NEED(spawn("/usr/bin/nosuch") == SPAWN_NOTFOUND);
    pid = spawn("/usr/bin/true");
    NEED(pid > 1);
    NEED(proc_info(pid, PROC_PARENT) == getpid());
    NEED(waitpid(pid) == 0);
    NEED(waitpid(pid) == -1); /* collected only once */
    return 1;
}

/* Fill every process slot: the next launch must say the table is full,
 * and killing the children must give the slots back. */
static int check_table(void)
{
    int pid[8];
    int room = proc_info(0, PROC_SYS_CAPACITY) - proc_info(0, PROC_SYS_LIVE);
    int n = 0;
    int full = 0;
    int stage = SPAWN_NODESC;
    int ok = 1;
    int i;

    while (n < 8 && (full = spawn_fg(SELF, "-loop")) >= 0)
        pid[n++] = full;
    if (full == SPAWN_NODESC)
        stage = spawn_stage("/usr/bin/true", "", 1);
    for (i = 0; i < n; i++) {
        if (proc_kill(pid[i]) || waitpid(pid[i]) != 143)
            ok = 0;
    }
    NEED(full == SPAWN_NODESC && stage == SPAWN_NODESC);
    NEED(n == room);
    NEED(ok);
    NEED(run("/usr/bin/true", "") == 0);
    return 1;
}

static int elapsed(int since)
{
    return (proc_info(0, PROC_SYS_IDLE) - since) & 32767;
}

static int check_timer(void)
{
    int t = proc_info(0, PROC_SYS_IDLE);
    int d;

    NEED(sleep_ticks(50) == 0); /* half a second at 100 Hz */
    d = elapsed(t);
    NEED(d >= 50);
    NEED(d <= 90);
    return 1;
}

/* The child must run while this process keeps computing. */
static int check_jobs(void)
{
    int pid = spawn_fg(SELF, "-file");
    int t = proc_info(0, PROC_SYS_IDLE);
    int ran = 0;
    int live;
    int killed;

    NEED(pid > 1);
    while (!ran && elapsed(t) < 300)
        ran = file_is("bg", "bg");
    live = proc_info(pid, PROC_STATE) != 0;
    killed = proc_kill(pid) == 0;
    t = waitpid(pid);
    NEED(ran);
    NEED(live);
    NEED(killed && t == 143);
    return 1;
}

static int signal_child(int sig)
{
    int pid = spawn_fg(SELF, "-loop");
    int gen;
    int ok;

    if (pid < 0)
        return -1;
    gen = proc_info(pid, PROC_GENERATION);
    (void)sleep_ticks(5);
    ok = proc_signal(pid, gen, 0) == 0 && proc_info(pid, PROC_STATE) != 0 &&
         proc_signal(pid, gen, sig) == 0;
    if (!ok)
        (void)proc_kill(pid);
    gen = waitpid(pid);
    return ok ? gen : -1;
}

static int check_signals(void)
{
    int pid;
    int tries;
    int ok;

    NEED(signal_child(SIGINT) == 130);
    NEED(signal_child(SIGKILL) == 137);
    NEED(signal_child(SIGTERM) == 143);
    pid = spawn_fg(SELF, "-catch");
    NEED(pid > 1);
    for (tries = 0; tries < 100 && proc_info(pid, PROC_SIGNALS) == 0; tries++)
        (void)sleep_ticks(2);
    ok = proc_signal(pid, proc_info(pid, PROC_GENERATION), SIGTERM) == 0;
    if (!ok)
        (void)proc_kill(pid);
    NEED(waitpid(pid) == 7 && ok);
    return 1;
}

static int check_pipes(void)
{
    int writer;
    int reader;
    int tries;
    int state = 0;
    int ended;

    NEED(put_file("a", SAMPLE));
    NEED(put_file("go",
                  "cat a | sort > o\n"
                  "cat /MANUAL.TXT | head -1 >> o\n" /* reader stops early */
                  "cat /MANUAL.TXT | wc > p\n"
                  "wc < /MANUAL.TXT > b\n"
                  "cat | wc >> o\n"));               /* no terminal: no input */
    NEED(run("/usr/bin/sh", "go") == 0);
    NEED(file_is("o", "fig\nfig\nkiwi 7\npear\n"
                      "TanuX PC manual (pre-1.0)\n0 0 0\n"));
    NEED(get_file("b") > 0);
    strcpy(want, text);
    NEED(file_is("p", want)); /* a long file arrives whole */
    /* A reader that never reads: the writer blocks on the full pipe, and
     * ends with 141 when the reader is gone. */
    writer = spawn_stage("/usr/bin/cat", "/MANUAL.TXT", 0);
    reader = spawn_stage(SELF, "-loop", 1);
    ended = writer > 1 && reader > 1 && stream_bind(writer, reader, -1, -1) == 0;
    for (tries = 0; ended && state != 4 && tries < 100; tries++) {
        (void)sleep_ticks(2);
        state = proc_info(writer, PROC_STATE);
    }
    if (reader > 1) {
        (void)proc_kill(reader);
        (void)waitpid(reader);
    }
    if (!ended)
        (void)proc_kill(writer);
    ended = waitpid(writer);
    NEED(state == 4);
    NEED(ended == 141);
    return 1;
}

/* Opens until refused, closes all, and returns how many opened. */
static int open_all(void)
{
    int fd[8];
    int n = 0;
    int i;
    int ok = 1;

    while (n < 8 && (fd[n] = gb_raw_open("/motd.txt")) >= 0)
        n++;
    for (i = 0; i < n; i++) {
        if (gb_raw_close(fd[i]))
            ok = 0;
    }
    return ok ? n : -1;
}

/* The second round shows that close gave every descriptor back. A close
 * of a closed one is not tried: the kernel prints a line about it. */
static int check_fds(void)
{
    NEED(open_all() == 5); /* descriptors 3 to 7 */
    NEED(open_all() == 5);
    return 1;
}

static void add(const char *s)
{
    strcpy(want + strlen(want), s);
}

/* The rotating 16-bit checksum of c_sdk/sdcc/ports/sum.c. */
static void add_sum(const char *s)
{
    char line[] = "00000     1\n";
    unsigned crc = 0;
    int i;

    while (*s) {
        crc = (crc >> 1) + ((crc & 1u) ? 0x8000u : 0u);
        crc = (crc + (unsigned char)*s++) & 0xffffu;
    }
    for (i = 4; i >= 0; i--) {
        line[i] = (char)('0' + crc % 10u);
        crc /= 10u;
    }
    add(line);
}

static int check_text(void)
{
    (void)gb_unlink("b");
    NEED(put_file("a", SAMPLE));
    NEED(put_file("go",
                  "sort a > o\n"
                  "uniq a >> o\n"
                  "grep kiwi a >> o\n"
                  "head -1 a >> o\n"
                  "tail -1 a >> o\n"
                  "wc a >> o\n"
                  "strings a >> o\n"
                  "sum a >> o\n"
                  "basename /x/y >> o\n"
                  "dirname /x/y >> o\n"
                  "cat < a >> o\n"
                  "echo hi there >> o\n"
                  "copy a b >> o\n"
                  "cmp a b >> o\n"
                  "ls /etc >> o\n"));
    NEED(run("/usr/bin/sh", "go") == 0);
    want[0] = 0;
    add("fig\nfig\nkiwi 7\npear\n");
    add("pear\nfig\nkiwi 7\n");
    add("kiwi 7\n");
    add("pear\n");
    add("kiwi 7\n");
    add("4 5 20\n");
    add("pear\nkiwi 7\n");
    add_sum(SAMPLE);
    add("y\n/x\n");
    add(SAMPLE);
    add("hi there\n");
    add("Copied.\n");
    add("Files are identical\n");
    NEED(get_file("o") > 0);
    NEED(memcmp(text, want, strlen(want)) == 0);
    /* ls: one name per line into a file; the user may have added some. */
    NEED(strlen(text) > strlen(want));
    return 1;
}

/* The file holds exactly LINE, with or without its line end. */
static int conf_is(const char *path, const char *line)
{
    int n = get_file(path);

    if (n > 0 && text[n - 1] == '\n')
        text[--n] = 0;
    if (n > 0 && text[n - 1] == '\r')
        text[--n] = 0;
    return n > 0 && strcmp(text, line) == 0;
}

/* Applied settings match /etc; anything invalid means the default.
 * The user's files are only read. */
static int check_config(void)
{
    NEED(tanux_input_info(TANUX_INPUT_SET) == TANUX_INPUT_SET_KEYBOARD);
    NEED(tanux_display_info(TANUX_DISP_SCALE) ==
         (conf_is("/etc/screen.conf", "scale=2") ? 2 : 3));
    NEED(tanux_store_info(TANUX_STORE_MODE) ==
         (conf_is("/etc/store.conf", "mode=live") ? TANUX_STORE_MODE_LIVE
                                                  : TANUX_STORE_MODE_FAST));
    NEED(tanux_display_info(TANUX_DISP_COLS) == 80);
    return 1;
}

/* /boot/version: "TanuX X" and "PC <milestone> experimental", read-only. */
static int check_version(void)
{
    static const char path[] = "/boot/version";
    const char *p = text;

    NEED(get_file(path) > 0);
    strcpy(want, text);
    NEED(memcmp(p, "TanuX ", 6) == 0);
    while (*p && *p != '\n')
        p++;
    NEED(memcmp(p, "\nPC ", 4) == 0);
    p++;
    while (*p && *p != '\n')
        p++;
    NEED(p[0] == '\n' && p[1] == 0);
    NEED(gb_raw_canwrite(path) == 0);
    NEED(gb_raw_openwrite(path, 1) < 0);
    NEED(gb_unlink(path) != 0 && mkdir("/boot/x") != 0);
    NEED(file_is(path, want));
    return 1;
}

/* Content area, argument limits, and the canvas of a killed program: the
 * screen shows it for a moment, then text must be back. */
static int check_graphics(void)
{
    const gfx_cell *cells = (const gfx_cell *)(const void *)block;
    int pid;
    int tries;
    int shown = 0;

    NEED(gfx_area(GFX_AREA_W) == 160u && gfx_area(GFX_AREA_H) == 144u);
    NEED(gfx_area(GFX_AREA_COLS) == 20u && gfx_area(GFX_AREA_ROWS) == 18u);
    memset(block, 0, 256);
    NEED(gb_tiles(0, 0, block) == -1 && gb_tiles(0, 9, block) == -1);
    NEED(gb_tiles(255, 2, block) == -1 && gb_tiles(255, 1, block) == 0);
    NEED(gb_tile_row(18, 0, 1, cells) == -1 && gb_tile_row(0, 19, 2, cells) == -1);
    NEED(gb_tile_row(0, 0, 0, cells) == -1 && gb_tile_row(0, 0, 21, cells) == -1);
    NEED(gb_tile_row(17, 0, 20, cells) == 0);
    NEED(gb_gfx_show(2) == -1);
    /* A pointer needs the canvas; a refused call leaves the event alone. */
    memset(&gb_mouse_event, 7, sizeof gb_mouse_event);
    NEED(gb_input_read(GB_INPUT_POINTER, &gb_mouse_event) == -1);
    NEED(gb_input_read(3, &gb_mouse_event) == -1);
    NEED(gb_mouse_event.source == 7 && gb_mouse_event.x == 7);
    NEED(gb_input_read(GB_INPUT_PAD, &gb_mouse_event) == 0);
    NEED(gb_mouse_event.source == GB_INPUT_SOURCE_PAD);
    NEED(gb_mouse_event.x == 0 && gb_mouse_event.buttons == 0);
    pid = spawn_fg(SELF, "-canvas");
    NEED(pid > 1);
    for (tries = 0; tries < 100 && !shown; tries++) {
        (void)sleep_ticks(2);
        shown = gb_tiles(255, 1, block) == -1; /* only its owner may draw */
    }
    (void)proc_kill(pid);
    NEED(waitpid(pid) == 143);
    NEED(shown);
    NEED(gb_tiles(255, 1, block) == 0);
    return 1;
}

static void point(gfx_u8 row, gfx_u8 col)
{
    ui_y = row;
    ui_x = col;
}

/* The GBUI calls that need no screen: hit boxes, bounds, text area and
 * character picker (docs/GBUI.md). */
static int check_gbui(void)
{
    static const gbui_item menu[] = {
        { 1, 0, 7, 1, 1, " Edit" }, { 1, 14, 6, 3, 0, " Print" }
    };
    static char buf[8];
    gbui_text *t = &gbui_text_area;

    NEED(gbui_menu(menu, 2) == 0 && gbui_window(" Test") == 0);
    NEED(ui_label(0, 14, 7, "", UI_NORMAL) == -1);
    NEED(ui_label(18, 0, 1, "", UI_NORMAL) == -1);
    point(1, 6);
    NEED(gbui_action(menu, 2, GB_POINTER_PRIMARY) == 1);
    NEED(gbui_action(menu, 2, GB_POINTER_SECONDARY) == 0);
    NEED(gbui_action(menu, 2, -1) == 0);
    point(1, 7);
    NEED(gbui_action(menu, 2, GB_POINTER_PRIMARY) == 0);
    point(1, 14); /* disabled */
    NEED(gbui_action(menu, 2, GB_POINTER_PRIMARY) == 0);
    NEED(!gbui_close(GB_POINTER_PRIMARY));
    point(0, 14);
    NEED(gbui_close(GB_POINTER_PRIMARY) && !gbui_close(-1));
    NEED(ui_poll() == -1); /* no canvas */
    NEED(gbui_prompt("x", text, 0) == GBUI_ERROR);

    memset(t, 0, sizeof *t);
    t->buf = buf;
    t->max = 4;
    t->rows = 2;
    NEED(gbui_text_type('a') == 0 && gbui_text_type(GB_KEY_ENTER) == 0);
    NEED(gbui_text_type('b') == 0 && gbui_text_type('c') == 0);
    NEED(gbui_text_type('d') == -1 && memcmp(buf, "a\nbc", 4) == 0);
    NEED(gbui_text_key(GB_UP) == 1 && t->pos == 1);
    NEED(gbui_text_key(GB_UP) == 0 && gbui_text_draw() == 0);
    NEED(gbui_text_type(GB_KEY_BACKSPACE) == 0 && t->len == 3 && *buf == '\n');
    NEED(gbui_text_type(GB_KEY_BACKSPACE) == -1);

    memset(&gbui_keys, 0, sizeof gbui_keys);
    NEED(gbui_picker_draw() == 0 && gbui_picker_key(GB_A) == 'a');
    NEED(gbui_picker_key(GB_RIGHT) == 0 && gbui_picker_key(GB_A) == 'b');
    NEED(gbui_picker_key(GB_SELECT) == 0 && gbui_picker_key(GB_A) == '1');
    return 1;
}

/* ---- guided checks ---- */

static int bits, ch;

/* Forget keys pressed before a prompt, including button presses. */
static void drain(void)
{
    while (gb_getchar_nb() >= 0)
        ;
    (void)poll_key();
}

/* Next key: button bits (C-012) and typed character (C-042b). At a
 * text console Backspace is B at once and its character on release, so
 * wait a moment after a bare B to tell Backspace from Esc. */
static void read_key(void)
{
    int i;

    do {
        bits = gb_key();
        ch = gb_key_char();
    } while (bits == 0 && ch == GB_KEY_NONE);
    if (bits != GB_B || ch != GB_KEY_NONE)
        return;
    for (i = 0; i < 40 && ch != GB_KEY_BACKSPACE; i++) {
        (void)sleep_ticks(2);
        ch = gb_key_char();
    }
    if (ch != GB_KEY_BACKSPACE)
        ch = GB_KEY_NONE;
}

struct key_check {
    const char *name;
    const char *prompt;
    int bits;
    int ch;
};

static const struct key_check keys[] = {
    { "Key Enter", "Press Enter", GB_A, GB_KEY_ENTER },
    { "Key Esc", "Press Esc", GB_B, GB_KEY_NONE },
    { "Key Backspace", "Press Backspace", GB_B, GB_KEY_BACKSPACE },
    { "Key Space", "Press Space", 0, ' ' },
    { "Key Ctrl tap", "Tap Ctrl alone", GB_START, GB_KEY_NONE },
    { "Key Alt tap", "Tap Alt alone", GB_SELECT, GB_KEY_NONE },
    { "Key Up", "Press Up", GB_UP, GB_KEY_NONE },
    { "Key Down", "Press Down", GB_DOWN, GB_KEY_NONE },
    { "Key Left", "Press Left", GB_LEFT, GB_KEY_NONE },
    { "Key Right", "Press Right", GB_RIGHT, GB_KEY_NONE },
    { "Key Ctrl+D", "Hold Ctrl and press D", GB_B | GB_START, GB_KEY_NONE },
    { "Key Alt+Enter", "Hold Alt and press Enter", GB_A, GB_KEY_NONE },
};

static void guide_key(const struct key_check *k)
{
    int tries;

    drain();
    say(k->prompt);
    say("\n");
    for (tries = 0; tries < 3; tries++) {
        read_key();
        if (bits == k->bits && ch == k->ch) {
            result(k->name, PASS, 0, 0);
            return;
        }
        if (ch == 's') {
            result(k->name, SKIP, 0, "skipped");
            return;
        }
        if (ch == 'n')
            break;
        say("  got buttons ");
        say_uint((unsigned)bits);
        say(", character ");
        say_uint(ch < 0 ? 0u : (unsigned)ch);
        say("\n");
    }
    result(k->name, FAIL, 0, 0);
}

/* Ctrl+C must type nothing and press no button. This kernel does not
 * deliver SIGINT yet, so the signal itself is a SKIP until it does. */
static void guide_ctrl_c(void)
{
    static const char name[] = "Key Ctrl+C";
    int got;

    drain();
    (void)sig_catch(SIGF_INT);
    say("Hold Ctrl and press C, then press Enter\n");
    read_key();
    got = sig_pending();
    (void)sig_catch(0);
    if (ch == 's')
        result(name, SKIP, 0, "skipped");
    else if (bits != GB_A || ch != GB_KEY_ENTER)
        result(name, FAIL, 0, 0);
    else if (got > 0 && (got & SIGF_INT))
        result(name, PASS, 0, 0);
    else
        result(name, SKIP, 0, "no signal on this build");
}

/* Chords without a meaning type nothing and press no button (C-042b), so
 * Enter must be the first key that arrives. */
static void guide_chords(void)
{
    static const char name[] = "Key chords";

    drain();
    say("Press Ctrl+K, then Alt+K, then Enter\n");
    read_key();
    if (ch == 's')
        result(name, SKIP, 0, "skipped");
    else
        result(name, bits == GB_A && ch == GB_KEY_ENTER ? PASS : FAIL, 0, 0);
}

/* The prompt and the reprint of G-Shell: the command shows once (C-011b). */
static void guide_line(void)
{
    static const char name[] = "Command line";
    char line[GB_LINE_MAX + 1];

    drain();
    say("Type hello and press Enter\n");
    if (gb_console_readline(line, "G-Shell  /test", 0) < 0) {
        gb_puts("\n");
        result(name, FAIL, 0, "cancelled");
        return;
    }
    if (*line) {
        gb_puts("> ");
        gb_puts(line);
        gb_puts("\n");
    }
    drain();
    say("Press Enter if /test> hello shows once, n if hello shows again below it\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
           ch == 's' ? "skipped" : 0);
}

static void guide_scroll(void)
{
    static const char name[] = "Shift+PageUp";
    char line[] = "scroll line 00\n";
    int i;

    for (i = 1; i <= 30; i++) {
        line[12] = (char)('0' + i / 10);
        line[13] = (char)('0' + i % 10);
        gb_puts(line); /* screen only, not the report */
    }
    drain();
    say("Press Shift+PageUp: SCROLL shows at the lower right with earlier lines.\n"
        "Then press Enter if it did, n if it did not\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
           ch == 's' ? "skipped" : 0);
}

/* The picture that x86/tests/canvas.sh compares pixel by pixel. */
static int show_picture(void)
{
    static const struct {
        const char *name;
        gfx_u8 pal;
    } rows[] = {
        { "cream   ", GFX_PAL_CREAM },
        { "navy    ", GFX_PAL_NAVY },
        { "mountain", GFX_PAL_MOUNTAIN },
        { "paint   ", GFX_PAL_ACCENT_PAINT },
        { "tasks   ", GFX_PAL_ACCENT_TASKS },
    };
    static const gfx_u8 art_ids[] = { 5, 6, 7, 8 };
    static gfx_u8 tile[5][16]; /* four solid colours and a corner */
    static gfx_u8 art[64];
    gfx_u8 i;
    gfx_u8 c;
    int bad = 0;

    for (c = 0; c < 4; c++) {
        for (i = 0; i < 16; i++)
            tile[c][i] = (c >> (i & 1)) & 1 ? 255 : 0;
    }
    for (i = 0; i < 16; i++)
        tile[4][i] = i < 2 ? 255 : 128;
    bad |= gfx_load(0, 5, tile[0]);
    bad |= ui_fill(0, 0, 20, 18, ' ', GFX_PAL_CREAM);
    bad |= ui_text(0, 1, " TanuX PC canvas  ", GFX_PAL_NAVY);
    bad |= ui_fill(0, 0, 1, 1, 4, GFX_TILE | GFX_PAL_NAVY);
    bad |= ui_fill(0, 19, 1, 1, 4, GFX_TILE | GFX_FLIP_X | GFX_PAL_NAVY);
    bad |= ui_fill(17, 0, 1, 1, 4, GFX_TILE | GFX_FLIP_Y | GFX_PAL_NAVY);
    bad |= ui_fill(17, 19, 1, 1, 4,
                   GFX_TILE | GFX_FLIP_X | GFX_FLIP_Y | GFX_PAL_NAVY);
    for (i = 0; i < 5; i++) {
        bad |= ui_text(2 + 2 * i, 1, rows[i].name, rows[i].pal);
        for (c = 0; c < 4; c++)
            bad |= ui_fill(2 + 2 * i, 10 + 2 * c, 2, 1, c, GFX_TILE | rows[i].pal);
    }
    bad |= ui_fill(12, 6, 1, 1, 'R' | GB_REVERSE, GFX_PAL_CREAM);
    bad |= ui_text(15, 1, "Enter if good", GFX_PAL_CREAM);
    bad |= ui_text(16, 1, "n bad   s skip", GFX_PAL_CREAM);
    /* Loading a tile that is on the screen changes the screen. */
    memset(art, 0, sizeof art);
    bad |= gfx_load(5, 4, art);
    bad |= ui_icon(12, 2, art_ids, GFX_PAL_CREAM);
    bad |= gb_gfx_show(GFX_CANVAS);
    for (i = 0; i < 16; i++) {
        for (c = 0; c < 16; c++)
            gfx_pixel(art, c, i, ((c >> 2) + (i >> 1)) & 3);
    }
    if (gfx_get(art, 4, 2) != 2)
        bad = -1;
    bad |= gfx_load(5, 4, art);
    return bad;
}

static void guide_canvas(void)
{
    static const char name[] = "Canvas";

    drain();
    say("A picture shows: five rows of clean colour blocks, a frame corner in\n"
        "each corner. Press Enter if it is good, n if not\n");
    if (show_picture()) {
        (void)gb_gfx_show(GFX_TEXT);
        result(name, FAIL, 0, "call failed");
        return;
    }
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    if (gb_gfx_show(GFX_TEXT))
        ch = 'n';
    result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
           ch == 's' ? "skipped" : 0);
}

static void put_num(const char *label, unsigned v)
{
    char num[5];

    num[0] = (char)('0' + v / 100u % 10u);
    num[1] = (char)('0' + v / 10u % 10u);
    num[2] = (char)('0' + v % 10u);
    num[3] = 0;
    gb_puts(label);
    gb_puts(num);
}

/* The box at the left edge: cells 0-7 of rows 6-11. */
#define BOX_ROW  6
#define BOX_COLS 8
#define BOX_ROWS 6

/* Move the pointer with the shared mouse.h and click in the box, with the
 * arrow keys and Enter or with the mouse. Every other button change is
 * printed (not in the report); x86/tests/mouse.sh reads those lines. */
static void guide_pointer(const char *name, const char *prompt, int source)
{
    static const gfx_u8 arrow[16] = { /* as in c_sdk/sdcc/lib/ui_session.c */
        128, 0, 192, 0, 160, 64, 144, 96, 136, 112, 188, 64, 200, 16, 152, 0
    };
    const gb_input_event *e = &gb_mouse_event;
    int bad = 0;
    int down;

    drain();
    say(prompt);
    bad |= ui_fill(0, 0, 20, 18, ' ', GFX_PAL_CREAM);
    bad |= ui_fill(BOX_ROW, 0, BOX_COLS, BOX_ROWS, ' ', GFX_PAL_NAVY);
    bad |= ui_text(BOX_ROW + 2, 1, "Click", GFX_PAL_NAVY);
    bad |= ui_text(BOX_ROW + 3, 1, "here", GFX_PAL_NAVY);
    bad |= ui_text(16, 1, "n bad   s skip", GFX_PAL_CREAM);
    bad |= gb_tiles(255, 1, arrow);
    bad |= gb_gfx_show(GFX_CANVAS);
    gb_mouse_x = (unsigned char)(gfx_area(GFX_AREA_W) / 2);
    gb_mouse_y = (unsigned char)(gfx_area(GFX_AREA_H) / 2);
    gb_mouse_old = 255;
    gb_mouse_held = 0;
    for (;;) {
        down = bad ? -1 : gb_mouse_frame();
        if (down < 0) {
            (void)gb_gfx_show(GFX_TEXT);
            result(name, FAIL, 0, "call failed");
            return;
        }
        ch = gb_key_char();
        if (ch == 'n' || ch == 's')
            break;
        if ((down & GB_POINTER_PRIMARY) && e->source == source &&
            e->x < 8 * BOX_COLS && e->y >= 8 * BOX_ROW &&
            e->y < 8 * (BOX_ROW + BOX_ROWS)) {
            ch = GB_KEY_ENTER;
            break;
        }
        if (down || e->button_up) {
            put_num("  at ", e->x);
            put_num(" ", e->y);
            put_num(" down ", (unsigned)down);
            put_num(" up ", e->button_up);
            put_num(" held ", e->buttons);
            put_num(" source ", e->source);
            gb_puts("\n");
        }
        yield();
    }
    if (gb_gfx_show(GFX_TEXT))
        ch = 'n';
    result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
           ch == 's' ? "skipped" : 0);
}

static void guide_pointers(void)
{
    guide_pointer("Arrow pointer",
                  "Move the pointer into the box with the arrow keys, press Enter\n",
                  GB_INPUT_SOURCE_PAD);
    guide_pointer("Mouse",
                  "Move the pointer into the box with the mouse, click left\n",
                  GB_INPUT_SOURCE_MOUSE);
}

/* A real GBUI window, menu and dialog. */
static void guide_gbui(void)
{
    static const char name[] = "GBUI window";
    static const gbui_item menu[] = {
        { 5, 1, 6, 1, 1, " Good" }, { 5, 8, 5, 2, 1, " Bad" },
        { 5, 14, 5, 3, 0, " Off" }
    };
    gfx_u8 row;
    int bad;
    int k;

    drain();
    say("A window shows. Click Good if it looks right, Bad if not; Off does\n"
        "nothing. Then click Yes in the dialog\n");
    bad = ui_start() || gbui_window(" HW test");
    for (row = 1; row < 18; row++)
        bad |= ui_label(row, 0, 20, "", UI_NORMAL);
    bad |= ui_label(3, 1, 18, "Click Good or Bad", UI_NORMAL);
    bad |= ui_label(16, 1, 18, "n bad   s skip", UI_NORMAL);
    bad |= gbui_menu(menu, 3);
    for (ch = 0; !bad && ch != 'n' && ch != 's' && ch != GB_KEY_ENTER;) {
        k = ui_poll();
        if (k < 0) {
            bad = 1;
            break;
        }
        ch = gb_key_char();
        if (ch == GB_KEY_ENTER) /* it clicks, and types as well */
            ch = 0;
        if (gbui_close(k) || gbui_action(menu, 3, k) > 1) {
            ch = 'n';
        } else if (gbui_action(menu, 3, k) == 1) {
            k = gbui_dialog(" Dialog", " Click Yes or No", "  Yes", "   No");
            bad = k == GBUI_ERROR;
            ch = k == GBUI_OK ? GB_KEY_ENTER : 'n';
        }
    }
    ui_end();
    if (bad)
        result(name, FAIL, 0, "call failed");
    else
        result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
               ch == 's' ? "skipped" : 0);
}

/* The real Desk, started and left by the user. */
static void guide_desk(void)
{
    static const char name[] = "Desk";
    int pid;

    drain();
    say("Press Enter to start Desk. Open each menu, then leave with System,\n"
        "Exit to shell\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    if (ch == GB_KEY_ENTER) {
        pid = spawn_fg("/usr/bin/desk", "");
        if (pid < 0 || waitpid(pid) != 0) {
            result(name, FAIL, 0, pid < 0 ? "not started" : "wrong status");
            return;
        }
        drain();
        say("Press Enter if Desk looked right, n if not\n");
        do
            read_key();
        while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    }
    result(name, ch == GB_KEY_ENTER ? PASS : ch == 'n' ? FAIL : SKIP, 0,
           ch == 's' ? "skipped" : 0);
}

/* The real Paint. The user draws and saves; the saved file decides. */
static void guide_paint(void)
{
    static const char name[] = "Paint";
    static const char picture[] = "/home/hwpaint.gfx";
    const char *note = 0;
    int size;
    int rc;

    drain();
    say("Press Enter to start Paint. In Paint press Enter to draw a dot, tap\n"
        "Ctrl, then press Enter to save\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    if (ch != GB_KEY_ENTER) {
        result(name, ch == 'n' ? FAIL : SKIP, 0, ch == 's' ? "skipped" : 0);
        return;
    }
    (void)gb_unlink(picture);
    rc = run("/usr/bin/paint", picture);
    size = get_file(picture);
    (void)gb_unlink(picture);
    text[4] = 0;
    if (rc)
        note = rc < 0 ? "not started" : "wrong status";
    else if (size != 68 || strcmp(text, "GBP1") != 0)
        note = "no picture saved";
    result(name, note ? FAIL : PASS, 0, note);
}

/* The real Notes and its menu helper. The saved file decides. */
static void guide_notes(void)
{
    static const char name[] = "Notes";
    static const char file[] = "/home/hwnotes.txt";
    const char *note = 0;
    int size;
    int rc;

    drain();
    say("Press Enter to start Notes. In Notes type a word, tap Ctrl, click\n"
        "Save, then hold Ctrl and press D\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    if (ch != GB_KEY_ENTER) {
        result(name, ch == 'n' ? FAIL : SKIP, 0, ch == 's' ? "skipped" : 0);
        return;
    }
    (void)gb_unlink(file);
    rc = run("/usr/bin/notes", file);
    size = get_file(file);
    (void)gb_unlink(file);
    if (rc)
        note = rc < 0 ? "not started" : rc == 3 ? "not saved" : "wrong status";
    else if (size <= 0)
        note = "no text saved";
    result(name, note ? FAIL : PASS, 0, note);
}

/* The real Files. It starts the preview and Notes, and Notes its menu:
 * with G-Shell and this test every process slot is used. */
static void guide_browser(void)
{
    static const char name[] = "File browser";
    static const char file[] = "/home/hwfiles.txt";
    const char *note = 0;
    int changed;
    int rc;

    drain();
    say("Press Enter to start Files. Click hwfiles.txt, Open, then Notes. Type a\n"
        "word, tap Ctrl, click Save, hold Ctrl and press D, then click Close\n");
    do
        read_key();
    while (ch != GB_KEY_ENTER && ch != 'n' && ch != 's');
    if (ch != GB_KEY_ENTER) {
        result(name, ch == 'n' ? FAIL : SKIP, 0, ch == 's' ? "skipped" : 0);
        return;
    }
    if (!put_file(file, "old\n")) {
        result(name, FAIL, 0, "no work file");
        return;
    }
    rc = run("/usr/bin/files", "/home");
    changed = get_file(file) > 0 && strcmp(text, "old\n") != 0;
    (void)gb_unlink(file);
    if (rc)
        note = rc < 0 ? "not started" : "wrong status";
    else if (!changed)
        note = "no text saved";
    result(name, note ? FAIL : PASS, 0, note);
}

/* ---- summary, report and power ---- */

static void cell(unsigned i)
{
    unsigned n;

    say(names[i]);
    for (n = strlen(names[i]); n < NAME_WIDTH; n++)
        say(" ");
    say(word(results[i]));
}

static void summary(void)
{
    unsigned rows = (count + 2u) / 3u;
    unsigned i;
    unsigned j;

    say("\nTanuX PC HW TEST SUMMARY\n");
    for (i = 0; i < rows; i++) {
        cell(i);
        for (j = i + rows; j < count; j += rows) {
            say("     ");
            cell(j);
        }
        say("\n");
    }
    say("PASS ");
    say_uint(passed);
    say("  FAIL ");
    say_uint(failed);
    say("  SKIP ");
    say_uint(skipped);
    say(failed ? "\nTESTS FAILED\n"
               : skipped ? "\nDONE; SOME SKIPPED\n" : "\nALL TESTS PASSED\n");
}

static int write_log(void)
{
    int fd = gb_raw_openwrite(LOG, 1);
    int ok;

    if (fd < 0)
        return 0;
    ok = gb_raw_write(fd, logbuf, loglen) == (int)loglen;
    if (gb_raw_close(fd))
        ok = 0;
    return ok;
}

static void offer_power(void)
{
    drain();
    gb_puts("Both save files: /home/hwtest.log must be there at the next start.\n"
            "r = reboot, o = power off, Enter = back to the shell\n");
    for (;;) {
        read_key();
        if (ch == GB_KEY_ENTER)
            return;
        if (ch == 'r') {
            (void)tanux_reboot();
            gb_puts("Reboot refused\n");
        } else if (ch == 'o') {
            (void)tanux_poweroff();
            gb_puts("Shutdown failed\n");
        }
    }
}

/* ---- child side of the job and signal checks ---- */

static int child(const char *mode)
{
    int i;

    if (strcmp(mode, "-catch") == 0)
        (void)sig_catch(SIGF_TERM);
    if (strcmp(mode, "-file") == 0)
        (void)put_file("bg", "bg");
    if (strcmp(mode, "-canvas") == 0)
        (void)gb_gfx_show(GFX_CANVAS);
    for (i = 0; i < 1000; i++) { /* ends by itself if never signalled */
        if (sig_pending() & SIGF_TERM)
            return 7;
        (void)sleep_ticks(2);
    }
    return 8;
}

int main(int argc, char **argv)
{
    unsigned i;
    int pager;
    int pager_step;

    if (argc > 1 && argv[1][0] == '-')
        return child(argv[1]);
    if (argc > 1 && strcmp(argv[1], "canvas") == 0) { /* only this check */
        guide_canvas();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "mouse") == 0) { /* only the pointer */
        guide_pointers();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "gbui") == 0) { /* only the window */
        guide_gbui();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "desk") == 0) { /* only Desk */
        guide_desk();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "paint") == 0) { /* only Paint */
        guide_paint();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "notes") == 0) { /* only Notes */
        guide_notes();
        return failed ? 1 : 0;
    }
    if (argc > 1 && strcmp(argv[1], "files") == 0) { /* only Files */
        guide_browser();
        return failed ? 1 : 0;
    }
    /* The checks need every free process slot (Game Boy: "Run bgstop
     * first."). G-Shell and hwtest hold two. */
    if (proc_info(0, PROC_SYS_LIVE) > 2) {
        gb_puts("Stop other jobs first\n");
        return 1;
    }
    cleanup();
    (void)mkdir(DIR);
    (void)chdir(DIR);
    pager = check_pager();
    pager_step = step;

    say("TanuX PC HW TEST\n");
    result("Pager pg", pager ? PASS : FAIL, pager_step, 0);
    run_auto("Console size", check_console);
    run_auto("Memory", check_memory);
    run_auto("Ramdisk", check_ramdisk);
    run_auto("Files", check_files);
    run_auto("Restore", check_restore);
    run_auto("Directories", check_dirs);
    run_auto("Child CWD", check_cwd);
    run_auto("Spawn and wait", check_spawn);
    run_auto("Process table", check_table);
    run_auto("Timer sleep", check_timer);
    run_auto("Background job", check_jobs);
    run_auto("Signals", check_signals);
    run_auto("Pipes", check_pipes);
    run_auto("FD limits", check_fds);
    run_auto("Text utilities", check_text);
    run_auto("Config files", check_config);
    run_auto("Boot version", check_version);
    run_auto("Graphics calls", check_graphics);
    run_auto("GBUI calls", check_gbui);
    cleanup();

    say("\nKey checks: do what each line asks.\n"
        "s skips a check, n marks it failed\n");
    for (i = 0; i < sizeof keys / sizeof keys[0]; i++)
        guide_key(&keys[i]);
    guide_ctrl_c();
    guide_chords();
    guide_line();
    guide_scroll();
    guide_canvas();
    guide_pointers();
    guide_gbui();
    guide_desk();
    guide_paint();
    guide_notes();
    guide_browser();

    summary();
    if (write_log()) {
        gb_puts("Report: pg " LOG "\n");
    } else {
        gb_puts("Cannot write " LOG "\n");
        failed++;
    }
    offer_power();
    return failed ? 1 : 0;
}
