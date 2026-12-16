#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
char *crt_argv[40];
int crt_args(char *raw, char *name) {
    int argc = 1;
    crt_argv[0] = name;
    while (*raw) {
        while (*raw == ' ') raw++;
        if (!*raw) break;
        if (argc == 39) break;
        crt_argv[argc++] = raw;
        while (*raw && *raw != ' ') raw++;
        if (*raw) { *raw = 0; raw++; }
    }
    crt_argv[argc] = 0;
    return argc;
}
int open(const char *path, int flags) { if (flags != 0 && flags != 1) return -1; return kopen(path,flags); }
int close(int fd) { if (fd < 3 || fd > 6) return -1; return kclose(fd); }
int seek(int fd, unsigned int offset) { if (fd < 3 || fd > 6) return -1; return kseek(fd,offset); }
int truncate(int fd) { if (fd < 3 || fd > 6) return -1; return ktruncate(fd); }
int read(int fd, char *buf, unsigned int count) {
    unsigned int done = 0;
    unsigned int chunk;
    int got;
    if (fd < 3 || fd > 6 || count > 32767) return -1;
    while (done < count) {
        chunk = count - done;
        if (chunk > 255) chunk = 255;
        got = kread(fd,buf+done,chunk);
        if (got == -1) { if (done) return done; return -1; }
        done += got;
        if (got != chunk) break;
    }
    return done;
}
int write(int fd, const char *buf, unsigned int count) {
    unsigned int done = 0;
    unsigned int chunk;
    int got;
    if (fd < 1 || fd > 6 || count > 32767) return -1;
    while (done < count) {
        chunk = count - done;
        if (chunk > 255) chunk = 255;
        got = kwrite(fd,buf+done,chunk);
        if (got == -1) { if (done) return done; return -1; }
        done += got;
        if (got != chunk) break;
    }
    return done;
}
int putchar(int c) { return kputc(c); }
int print(const char *s) { kputs(s); return 0; }
int puts(const char *s) { kputs(s); kputc('\n'); return 0; }
int fgetc(int fd) { char ch; int r = kread(fd,&ch,1); if (r != 1) return -1; return ch; }
void *malloc(unsigned int n) { return kalloc(n); }
unsigned int strlen(const char *s) { unsigned int n=0; while (*s++) n++; return n; }
int strcmp(const char *a,const char *b) { while (*a && *a == *b) { a++; b++; } return *a-*b; }
int isspace(int c) { return c == ' ' || (c >= 9 && c <= 13); }
unsigned int atoi(const char *s) { unsigned int n=0; while (*s >= '0' && *s <= '9') { n = n+n+n+n+n+n+n+n+n+n+*s-'0'; s++; } return n; }
int print_uint(unsigned int n) {
    unsigned int place=10000; unsigned int digit; int printed=0;
    while (place) {
        digit=0;
        while (n >= place) { n-=place; digit++; }
        if (digit || printed || place==1) { kputc('0'+digit); printed=1; }
        if (place==10000) place=1000;
        else if (place==1000) place=100;
        else if (place==100) place=10;
        else if (place==10) place=1;
        else place=0;
    }
    return 0;
}
