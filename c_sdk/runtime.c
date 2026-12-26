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
/* O_RDONLY, O_WRONLY|O_CREAT or O_RDWR|O_CREAT. The kernel call creates for any
   nonzero value and has no "write, but do not create", so the rest is refused. */
int open(const char *path, int flags) { if (flags != 0 && flags != 5 && flags != 6) return -1; return kopen(path,flags); }
int close(int fd) { if (fd < 3 || fd > 6) return -1; return kclose(fd); }
int seek(int fd, unsigned int offset) { if (fd < 3 || fd > 6) return -1; return kseek(fd,offset); }
int truncate(int fd) { if (fd < 3 || fd > 6) return -1; return ktruncate(fd); }
int read(int fd, char *buf, unsigned int count) {
    unsigned int done = 0;
    unsigned int chunk;
    int got;
    if (count > 32767) return -1;
    if (fd == 0) { while (done < count) { got=kgetchar(); if(got==-1) break; buf[done++]=got; if(got==10) break; } return done; }
    if (fd < 3 || fd > 6) return -1;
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
/* Opaque FILE* tokens: fd + 1. Never dereference. */
char stream_state[7];
FILE *fopen(const char *path,const char *mode) {
    int fd;
    if(!mode[0] || (mode[1] && (mode[1]!='b' || mode[2]))) return 0;
    if (mode[0]=='r') fd=open(path,0);
    else if (mode[0]=='w' || mode[0]=='a') {
        fd=open(path,5); if(fd==-1) return 0;
        if(mode[0]=='w') { if(truncate(fd)==-1) { close(fd); return 0; } }
        else { if(kend(fd)==-1) { close(fd); return 0; } }
    } else return 0;
    if(fd==-1) return 0;
    if(mode[0]=='r') stream_state[fd]=4; else stream_state[fd]=8; return (FILE *)(fd+1);
}
int fclose(FILE *f) { int fd=(int)f-1; if(fd<3 || fd>6) return -1; stream_state[fd]=0; return close(fd); }
int fgetc(FILE *f) {
    int fd=(int)f-1; char ch; int r;
    if(fd==0) { r=kgetchar(); if(r==-1) stream_state[0]|=1; return r; }
    if(fd>6) return -1;
    if(!(stream_state[fd]&4)) { stream_state[fd]|=2; return -1; }
    r=kread(fd,&ch,1); if(r!=1) { if(r==0) stream_state[fd]|=1; else stream_state[fd]|=2; return -1; } return ch;
}
int getchar(void) { return fgetc(stdin); }
int fputc(int c,FILE *f) {
    int fd=(int)f-1; char ch=c;
    if(fd>6) return -1;
    if(!fd || (fd>=3 && !(stream_state[fd]&8))) { stream_state[fd]|=2; return -1; }
    if(kwrite(fd,&ch,1)!=1) { stream_state[fd]|=2; return -1; } return ch;
}
int fputs(const char *s,FILE *f) { while(*s) { if(fputc(*s++,f)==-1) return -1; } return 0; }
int feof(FILE *f) { int fd=(int)f-1; if(fd>6) return 0; return stream_state[fd]&1; }
int ferror(FILE *f) { int fd=(int)f-1; if(fd>6) return 1; return stream_state[fd]&2; }
void clearerr(FILE *f) { int fd=(int)f-1; if(fd<=6) stream_state[fd]&=12; }
char *fgets(char *s,int n,FILE *f) { int i=0,c; if(n==0 || n>32767) return 0; while(i+1<n) { c=fgetc(f); if(c==-1) { if(!i) return 0; break; } s[i++]=c; if(c==10) break; } s[i]=0; return s; }
unsigned int fread(char *s,unsigned int size,unsigned int count,FILE *f) {
    unsigned int i=0,j; int c; if(!size) return 0;
    while(i<count) { j=0; while(j<size) { c=fgetc(f); if(c==-1) return i; *s++=c; j++; } i++; } return i;
}
unsigned int fwrite(const char *s,unsigned int size,unsigned int count,FILE *f) {
    unsigned int i=0,j; if(!size) return 0;
    while(i<count) { j=0; while(j<size) { if(fputc(*s++,f)==-1) return i; j++; } i++; } return i;
}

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

char *strcpy(char *d,const char *s) { char *r=d; while((*d++=*s++)) {} return r; }
char *strchr(const char *s,int c) { while(*s) { if(*s==c) return (char *)s; s++; } if(c==0) return (char *)s; return 0; }
void *memcpy(char *d,const char *s,unsigned int n) { char *r=d; while(n) { *d++=*s++; n--; } return r; }
void *memset(char *d,int c,unsigned int n) { char *r=d; while(n) { *d++=c; n--; } return r; }
int memcmp(const char *a,const char *b,unsigned int n) { while(n) { if(*a!=*b) return *a-*b; a++; b++; n--; } return 0; }
/* printf-family helpers. Specializations supply format literals at compile time. */
int fmt_char(char *dest,unsigned int cap,unsigned int pos,int console,int c) {
    if(console) kputc(c);
    else if(cap && pos<cap-1) dest[pos]=c;
    return 1;
}
int fmt_text(char *dest,unsigned int cap,unsigned int pos,int console,const char *s) {
    unsigned int n=0;
    if(!s) s="(null)";
    while(*s) { fmt_char(dest,cap,pos+n,console,*s++); n++; }
    return n;
}
int fmt_number(char *dest,unsigned int cap,unsigned int pos,int console,unsigned int n,int base,int is_signed,int upper) {
    unsigned int place,digit,count=0; int started=0; int ch;
    if(is_signed && n>=32768) { fmt_char(dest,cap,pos,console,'-'); count++; n=0-n; }
    if(base==16) place=4096; else place=10000;
    while(place) {
        digit=0;
        while(n>=place) { n-=place; digit++; }
        if(digit || started || place==1) {
            ch='0'+digit;
            if(digit>9) { if(upper) ch='A'+digit-10; else ch='a'+digit-10; }
            fmt_char(dest,cap,pos+count,console,ch); count++; started=1;
        }
        if(base==16) {
            if(place==4096) place=256; else if(place==256) place=16; else if(place==16) place=1; else place=0;
        } else {
            if(place==10000) place=1000; else if(place==1000) place=100; else if(place==100) place=10; else if(place==10) place=1; else place=0;
        }
    }
    return count;
}

/* Call another independently linked code bank at D000. */
int far_call(unsigned int bank) { return kfar(bank); }

/* Portable byte-string helpers for the constrained C profile. */
int strncmp(const char *a,const char *b,unsigned int n) {
    while(n) { if(*a!=*b) return *a-*b; if(!*a) return 0; a++; b++; n--; } return 0;
}
char *strncpy(char *d,const char *s,unsigned int n) {
    char *r=d; while(n && *s) { *d++=*s++; n--; }
    while(n) { *d++=0; n--; } return r;
}
char *strrchr(const char *s,int c) {
    char *r=0; while(*s) { if(*s==c) r=(char *)s; s++; } if(!c) return (char *)s; return r;
}
void *memmove(char *d,const char *s,unsigned int n) {
    char *r=d;
    if((unsigned int)d>(unsigned int)s) { while(n) { n--; d[n]=s[n]; } }
    else { while(n) { *d++=*s++; n--; } } return r;
}
int isdigit(int c) { return c>='0' && c<='9'; }
int isalpha(int c) { return (c>='a' && c<='z') || (c>='A' && c<='Z'); }
int toupper(int c) { if(c>='a' && c<='z') return c-32; return c; }
int tolower(int c) { if(c>='A' && c<='Z') return c+32; return c; }
