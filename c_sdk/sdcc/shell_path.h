#ifndef GB_SHELL_PATH_H
#define GB_SHELL_PATH_H
#include <unistd.h>
#include <string.h>
#include "gbunix.h"
/* Both shells use the same explicit search order. No cached directory
 * state: an independent app may create or remove a user installation. */
static int shell_path(const char *cmd,char *path){
    const char *q=cmd;
    char *d=path;
    while(*q && *q!='/')++q;
    if(*q){while((*d++=*cmd++));return 1;}
    if(strlen(cmd)>GB_NAME_MAX)return 0;
    q="/usr/local/bin/";while(*q)*d++=*q++;
    q=cmd;while((*d++=*q++));
    if(gb_raw_resolve(path)>=0)return 1;
    d=path;q="/usr/bin/";while(*q)*d++=*q++;
    while((*d++=*cmd++));
    return 1;
}
#endif
