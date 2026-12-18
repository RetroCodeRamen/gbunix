#include <unistd.h>
#include <stdio.h>
#include "streams.h"
#include "shell_args.h"
static char entry[13];
int main(void){
    const char *s=shell_args();int dir=gb_raw_resolve(*s?s:"."),n=0;
    if(dir<0)return 2;
    while((n=dir_next(dir,n,entry))>=0){puts(entry);++n;}
    return n==-1?0:2;
}
