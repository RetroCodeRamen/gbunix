/* Validate a complete staged GBX before atomically publishing it. The source
 * pathname is consumed on success. No reflashing or replacement of running RAM. */
#include "gbunix.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static unsigned char b[64];
int main(int argc,char **argv){
    int fd,n,raw=0;
    unsigned int left, banks, mode;
    if(argc==4 && !strcmp(argv[1],"-r")){raw=1;++argv;--argc;}
    if(argc!=3 || strcmp(argv[1],argv[2])==0){
        puts("install [-r] SRC DST");return 2;
    }
    if(raw){
        if(gb_publish(argv[1],argv[2])){puts("Install refused");return 1;}
        puts("Installed");return 0;
    }
    fd=gb_raw_open(argv[1]);
    if(fd<0){puts("Open failed");return 1;}
    if(gb_raw_read(fd,b,8)!=8 || memcmp(b,"GBX\4",4))goto bad;
    left=b[4]|((unsigned int)b[5]<<8);banks=b[6];mode=b[7];
    if(!left || left>24576u || banks!=((left-1)>>12) || mode>3 ||
       (mode==2 && banks!=1) || ((mode==1||mode==3)&&banks))goto bad;
    while(left){
        n=left>sizeof(b)?sizeof(b):left;
        if(gb_raw_read(fd,b,n)!=n)goto bad;
        left-=n;
    }
    if(gb_raw_read(fd,b,1)!=0)goto bad;
    if(gb_raw_close(fd)||gb_publish(argv[1],argv[2])){
        puts("Install refused");return 1;
    }
    puts("Installed");return 0;
bad:
    gb_raw_close(fd);puts("Invalid GBX");return 1;
}
