#ifndef GB_SDCC_UNISTD_H
#define GB_SDCC_UNISTD_H
#include "gbunix.h"
#include "fcntl.h"
#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2
#define gb_raw_open ((int (*)(const char *))0x3060u)
#define gb_raw_create ((int (*)(const char *))0x3063u)
#define gb_raw_close ((int (*)(int))0x3066u)
#define gb_raw_read ((int (*)(int,void *,unsigned int))0x3069u)
#define gb_raw_write ((int (*)(int,const void *,unsigned int))0x306cu)
#define gb_raw_seek ((int (*)(int,unsigned int))0x306fu)
#define gb_raw_end ((int (*)(int))0x3072u)
#define gb_raw_truncate ((int (*)(int))0x3075u)
#define gb_raw_resolve ((int (*)(const char *))0x3078u)
static unsigned char gb_modes[4];
static int gb_valid(int fd) { return fd>=3 && fd<=6 && gb_modes[fd-3]; }
/* Two-argument open: no permission bits, no O_EXCL or O_NONBLOCK.
 * Writable opens of ROM resources are rejected. */
static int open(const char *path,int flags) {
    int fd; unsigned char mode;
    if(flags<0 || (flags&~31) || (flags&3)==3) return -1;
    mode=(flags&3)==O_RDONLY?1:((flags&3)==O_WRONLY?2:3);
    if((flags&(O_TRUNC|O_APPEND|O_CREAT)) && !(mode&2)) return -1;
    if((mode&2) && gb_raw_resolve(path)>=48)return -1;
    fd=(flags&O_CREAT)?gb_raw_create(path):gb_raw_open(path);
    if(fd<0 || fd>3) return -1;
    if((flags&O_TRUNC) && gb_raw_truncate(fd)<0) { gb_raw_close(fd);return -1; }
    if((flags&O_APPEND) && gb_raw_end(fd)<0) { gb_raw_close(fd);return -1; }
    gb_modes[fd]=mode|((flags&O_APPEND)?4:0);
    return fd+3;
}
static int close(int fd) {
    if(!gb_valid(fd)) return -1;
    if(gb_raw_close(fd-3)<0) return -1;
    gb_modes[fd-3]=0;return 0;
}
static int read(int fd,void *buffer,unsigned int count) {
    unsigned char *p=buffer;
    unsigned int done=0,chunk;int n;
    if(count>32767 || (fd!=0 && (!gb_valid(fd) || !(gb_modes[fd-3]&1)))) return -1;
    while(done<count) {
        if(fd==0) {
            n=gb_getchar(); if(n<0) break;
            p[done++]=n; if(n==10) break;
        } else {
            chunk=count-done; if(chunk>255)chunk=255;
            n=gb_raw_read(fd-3,p+done,chunk);
            if(n<0)return done?(int)done:-1;
            done+=n;if((unsigned int)n<chunk)break;
        }
    }
    return done;
}
static int write(int fd,const void *buffer,unsigned int count) {
    const unsigned char *p=buffer;
    unsigned int done=0,chunk;int n;
    if(count>32767 || (fd!=1 && fd!=2 && (!gb_valid(fd)||!(gb_modes[fd-3]&2))))return -1;
    if(fd==1 || fd==2){while(done<count)gb_putc(p[done++]);return done;}
    if((gb_modes[fd-3]&4)&&count&&gb_raw_end(fd-3)<0)return -1;
    while(done<count){
        chunk=count-done;if(chunk>255)chunk=255;
        n=gb_raw_write(fd-3,p+done,chunk);
        if(n<0)return done?(int)done:-1;
        done+=n;if((unsigned int)n<chunk)break;
    }
    return done;
}
static int seek(int fd,unsigned int offset) {
    if(!gb_valid(fd))return -1;
    return gb_raw_seek(fd-3,offset);
}
static int truncate(int fd) {
    if(!gb_valid(fd)||!(gb_modes[fd-3]&2))return -1;
    return gb_raw_truncate(fd-3);
}
#endif
