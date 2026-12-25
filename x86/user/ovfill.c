/* Packed helper for x86/tests/writefs.sh. Not a GBC application. */
#include <unistd.h>
#include <stdio.h>
#include <string.h>

#define OV_ENTRY_BOUND 128u
#define OV_DATA_BOUND  1048576u

static void put_name(char *path, unsigned n)
{
    path[0] = '/';
    path[1] = 'h';
    path[2] = 'o';
    path[3] = 'm';
    path[4] = 'e';
    path[5] = '/';
    path[6] = 'n';
    path[7] = (char)('0' + (n / 100u) % 10u);
    path[8] = (char)('0' + (n / 10u) % 10u);
    path[9] = (char)('0' + n % 10u);
    path[10] = 0;
}

static int path_open(const char *path)
{
    int fd = gb_raw_open(path);

    if (fd < 0)
        return 0;
    gb_raw_close(fd);
    return 1;
}

static int unlink_fill_files(unsigned made)
{
    char path[16];
    unsigned n;

    for (n = 0; n < made; n++) {
        put_name(path, n);
        if (gb_unlink(path) != 0)
            return -1;
    }
    return 0;
}

static int fill_entries(unsigned *made_out)
{
    char path[16];
    unsigned n;
    unsigned made = 0;
    int fd;

    for (n = 0; n < OV_ENTRY_BOUND + 8u; n++) {
        put_name(path, n);
        fd = gb_raw_create(path);
        if (fd < 0)
            break;
        gb_raw_close(fd);
        made++;
    }
    if (made_out)
        *made_out = made;
    if (n >= OV_ENTRY_BOUND + 8u)
        return -1;
    if (made != OV_ENTRY_BOUND)
        return -1;
    return 0;
}

static int leftover_paths(void)
{
    static const char *const paths[] = {
        "/home/n000",
        "/home/s",
        "/home/sout",
        "/home/fc",
        "/home/ed",
        "/home/big",
        "/home/rf",
        "/home/w/a",
        "/home/w/b",
        "/zz",
        "/usr/local/bin/chello",
        0
    };
    unsigned i;

    for (i = 0; paths[i] != 0; i++) {
        if (path_open(paths[i]))
            return -1;
    }
    return 0;
}

int main(int argc, char **argv)
{
    char path[16];
    unsigned n = 0;
    unsigned made = 0;
    int fd;
    const char *mode = (argc > 1 && argv[1]) ? argv[1] : "fill";

    if (!strcmp(mode, "copyup")) {
        fd = gb_raw_openwrite("/usr/bin/echo", 0);
        if (fd < 0) {
            puts("ovfill: copyup failed");
            return 2;
        }
        gb_raw_close(fd);
        puts("copyup ready");
        return 0;
    }

    if (!strcmp(mode, "raw")) {
        char buf[8];
        int n;
        int rc;

        gb_unlink("/home/rf");
        fd = gb_raw_create("/home/rf");
        if (fd < 0) {
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_raw_write(fd, "abcd", 4) != 4) {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_raw_seek(fd, 2) != 0) {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        n = gb_raw_read(fd, buf, 2);
        if (n != 2 || buf[0] != 'c' || buf[1] != 'd') {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_raw_end(fd) != 0) {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_raw_write(fd, "e", 1) != 1) {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_raw_truncate(fd) != 0 || gb_raw_seek(fd, 0) != 0) {
            gb_raw_close(fd);
            puts("ovfill: raw failed");
            return 2;
        }
        n = gb_raw_read(fd, buf, 1);
        gb_raw_close(fd);
        if (n != 0) {
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_replace_if("/home/rf", "zz", 2, "yy", 2) != -3) {
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_replace_if("/home/rf", "zz", 2, 0, 225u) != -1) {
            puts("ovfill: raw failed");
            return 2;
        }
        if (gb_replace_if("/home/rf", "ok", 2, 0, GB_ANY) != 0) {
            puts("ovfill: raw failed");
            return 2;
        }
        gb_unlink("/home/rf");

        fd = gb_raw_create("/home/big");
        if (fd < 0) {
            puts("ovfill: raw failed");
            return 2;
        }
        {
            static unsigned char chunk[256];
            unsigned total = 0;
            int wr;

            for (n = 0; n < (int)sizeof chunk; n++)
                chunk[n] = 'x';
            /* The 1 MiB cap is overlay-wide. Earlier writefs steps can
             * leave files such as /zz, so this fill must consume the
             * remaining bytes, including a short committed prefix. */
            for (;;) {
                wr = gb_raw_write(fd, chunk, sizeof chunk);
                if (wr > 0)
                    total += (unsigned)wr;
                if (wr < (int)sizeof chunk)
                    break;
                if (total > OV_DATA_BOUND)
                    break;
            }
            while (total < OV_DATA_BOUND) {
                wr = gb_raw_write(fd, chunk, 1);
                if (wr != 1)
                    break;
                total++;
            }
            wr = gb_raw_write(fd, chunk, 1);
            gb_raw_close(fd);
            if (wr == 1 || total == 0 || total > OV_DATA_BOUND) {
                gb_unlink("/home/big");
                gb_unlink("/home/rf");
                puts("ovfill: raw failed");
                return 2;
            }
        }
        fd = gb_raw_create("/home/rf");
        if (fd < 0) {
            gb_unlink("/home/big");
            puts("ovfill: raw failed");
            return 2;
        }
        gb_raw_close(fd);
        rc = gb_replace_if("/home/rf", "abcd", 4, 0, GB_ANY);
        gb_unlink("/home/big");
        gb_unlink("/home/rf");
        if (rc != -2) {
            puts("ovfill: raw failed");
            return 2;
        }
        puts("raw ok");
        return 0;
    }

    if (!strcmp(mode, "script")) {
        static const char body[] = "cat /motd.txt > /home/sout\n";
        fd = gb_raw_create("/home/s");
        if (fd < 0)
            return 2;
        if (gb_raw_write(fd, body, sizeof body - 1u) != (int)(sizeof body - 1u)) {
            gb_raw_close(fd);
            return 2;
        }
        gb_raw_close(fd);
        puts("script ready");
        return 0;
    }

    /* For persist.sh: leave a file that the save area cannot hold. */
    if (!strcmp(mode, "disk")) {
        static unsigned char block[1024];

        fd = gb_raw_create("/home/big");
        if (fd < 0)
            return 2;
        for (n = 0; n < 512u; n++) {
            if (gb_raw_write(fd, block, sizeof block) != (int)sizeof block)
                return 2;
        }
        gb_raw_close(fd);
        puts("disk ready");
        return 0;
    }

    if (!strcmp(mode, "bytes")) {
        static unsigned char chunk[256];
        unsigned total = 0;
        int wr;

        for (n = 0; n < sizeof chunk; n++)
            chunk[n] = 'x';
        fd = gb_raw_create("/home/big");
        if (fd < 0) {
            puts("ovfill: bound missed");
            return 2;
        }
        for (;;) {
            wr = gb_raw_write(fd, chunk, sizeof chunk);
            if (wr < (int)sizeof chunk)
                break;
            total += (unsigned)wr;
            if (total > OV_DATA_BOUND)
                break;
        }
        gb_raw_close(fd);
        if (wr == (int)sizeof chunk || total != OV_DATA_BOUND) {
            gb_unlink("/home/big");
            puts("ovfill: bound missed");
            return 2;
        }
        puts("ovfill: enospc");
        print_uint(total);
        putchar(10);
        gb_unlink("/home/big");
        return 0;
    }

    if (!strcmp(mode, "clean")) {
        for (n = 0; n < 200u; n++) {
            put_name(path, n);
            gb_unlink(path);
        }
        gb_unlink("/home/s");
        gb_unlink("/home/sout");
        gb_unlink("/home/fc");
        gb_unlink("/home/ed");
        gb_unlink("/home/big");
        gb_unlink("/home/rf");
        gb_unlink("/home/w/a");
        gb_unlink("/home/w/b");
        gb_unlink("/zz");
        gb_unlink("/usr/local/bin/chello");
        gb_rmdir("/home/w");
        gb_restore("/MANUAL.TXT");
        gb_restore("/usr/bin/cat");
        gb_restore("/usr/bin/echo");
        gb_restore("/usr/local/bin");
        gb_rmdir("/home/d");
        gb_rmdir("/home/e");
        if (leftover_paths() != 0) {
            puts("ovfill: leftover");
            return 2;
        }
        if (fill_entries(&made) != 0) {
            unlink_fill_files(made);
            puts("ovfill: leftover");
            return 2;
        }
        if (unlink_fill_files(made) != 0) {
            puts("ovfill: leftover");
            return 2;
        }
        puts("cleaned");
        return 0;
    }

    if (fill_entries(&made) != 0) {
        unlink_fill_files(made);
        puts("ovfill: bound missed");
        return 2;
    }
    puts("ovfill: enospc");
    print_uint(made);
    putchar(10);
    if (unlink_fill_files(made) != 0) {
        puts("ovfill: bound missed");
        return 2;
    }
    return 0;
}
