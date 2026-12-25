/* Bounded bytewise line sort, unsigned comparisons, retains duplicates. */
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include "shell_args.h"
static char data[SORT_BYTES_MAX],*lines[SORT_LINES_MAX];
static unsigned char buf[64],count;
static unsigned int used,start;
static int finish(void){
    unsigned char i=count;
    if(i==SORT_LINES_MAX || used>=sizeof(data))return 0;
    data[used++]=0;
    while(i && strcmp(lines[i-1],data+start)>0){
        lines[i]=lines[i-1];--i;
    }
    lines[i]=data+start;++count;start=used;
    return 1;
}
int main(void){
    const char *path=shell_args();
    int fd=-1,n,i;
    if(*path){
        fd=gb_raw_open(path);
        if(fd<0)return 2;
    }
    for(;;){
        if(fd<0){
            n=gb_getchar();if(n<0)break;
            buf[0]=n;n=1;
        }else{
            n=gb_raw_read(fd,buf,sizeof(buf));
            if(n<0)goto bad;
            if(!n)break;
        }
        for(i=0;i<n;++i){
            if(buf[i]==10){if(!finish())goto bad;}
            else{
                if(!buf[i] || used-start==GB_TEXT_LINE_MAX || used>=sizeof(data)-1)goto bad;
                data[used++]=buf[i];
            }
        }
    }
    if(used>start && !finish())goto bad;
    if(fd>=0)gb_raw_close(fd);
    for(i=0;i<count;++i)puts(lines[i]);
    return 0;
bad:
    if(fd>=0)gb_raw_close(fd);
    return 2;
}
