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
#define gb_raw_canwrite ((int (*)(const char *))0x30bdu)
#define gb_unlink ((int (*)(const char *))0x311au)
#define gb_restore ((int (*)(const char *))0x311du)
#define gb_raw_openwrite ((int (*)(const char *,unsigned int))0x3120u)
#define gb_rename ((int (*)(const char *,const char *))0x3123u)
#define gb_rmdir ((int (*)(const char *))0x3126u)
#define gb_factory_reset ((int (*)(unsigned int))0x3117u)
#define gb_recovery_reboot() gb_factory_reset(0x5242u)
#define gb_publish ((int (*)(const char *,const char *))0x30c3u)
/* Synchronous journaled save. Expected length 0xffff requires absence,
 * 0xfffe allows either state, 0..224 compares all existing bytes. */
#define GB_REPLACE_MAX 224u
#define GB_ABSENT 0xffffu
#define GB_ANY 0xfffeu
#define gb_replace_if ((int (*)(const char *,const void *,unsigned int,const void *,unsigned int))0x30f9u)
#define gb_replace(path,data,len) gb_replace_if((path),(data),(len),0,GB_ANY)
#define gb_raw_resolve ((int (*)(const char *))0x3078u)
#define chdir ((int (*)(const char *))0x30dbu)
#define mkdir ((int (*)(const char *))0x30deu)
int open(const char *,int);
int close(int);
int read(int,void *,unsigned int);
int write(int,const void *,unsigned int);
int seek(int,unsigned int);
int truncate(int);
#endif
