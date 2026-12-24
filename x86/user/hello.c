/* Tiny freestanding i386 test program. Prints argc/argv, then exits. */

static int sys_write(int fd, const char *buf, unsigned n)
{
    int rc;

    __asm__ volatile("int $0x80"
                     : "=a"(rc)
                     : "a"(3), "b"(fd), "c"(buf), "d"(n)
                     : "memory");
    return rc;
}

static unsigned slen(const char *s)
{
    unsigned n = 0;

    while (s[n])
        n++;
    return n;
}

static void puts1(const char *s)
{
    sys_write(1, s, slen(s));
}

static void putu(unsigned v)
{
    char tmp[11];
    char out[11];
    unsigned n = 0;
    unsigned i;

    if (v == 0) {
        puts1("0");
        return;
    }
    while (v != 0) {
        tmp[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    sys_write(1, out, n);
}

int main(int argc, char **argv)
{
    int i;

    puts1("hello: argc=");
    putu((unsigned)argc);
    puts1("\n");
    for (i = 0; i < argc; i++) {
        puts1("hello: argv");
        putu((unsigned)i);
        puts1("=");
        puts1(argv[i] ? argv[i] : "");
        puts1("\n");
    }
    return 0;
}
