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
    if(gb_raw_read(fd,b,8)!=8 || memcmp(b,"GBX",3))goto bad;
    left=b[4]|((unsigned int)b[5]<<8);banks=b[6];mode=b[7];
    if(!left || left>24576u || banks!=((left-1)>>12))goto bad;
    if(b[3]==5){
        unsigned int payload=left,mem,count,off,next=0,pos=16+left,target,kind;
        unsigned char aux=0,reloc=mode&128;
        mode&=127;
        if(mode>3 || (reloc&&(banks||mode==2)))goto bad;
        if((mode==2&&banks!=1)||((mode==1||mode==3)&&banks))goto bad;
        if(gb_raw_read(fd,b,8)!=8||b[2]||b[3]||b[6]||b[7])goto bad;
        mem=b[0]|((unsigned int)b[1]<<8);
        count=b[4]|((unsigned int)b[5]<<8);
        if(mem>4096u || mem<(banks?4096u:payload)||count>payload||(!reloc&&count))goto bad;
        while(left){
            n=left>sizeof(b)?sizeof(b):left;
            if(gb_raw_read(fd,b,n)!=n)goto bad;
            left-=n;
        }
        while(count--){
            if(pos>65532u||gb_raw_read(fd,b,2)!=2)goto bad;
            off=b[0]|((unsigned int)(b[1]&63)<<8);
            kind=b[1]>>6;pos+=2;
            if(kind==3||off<next||off>=payload||(!kind&&off+1>=payload))goto bad;
            next=off+(kind?1:2);
            if(kind){if(gb_raw_read(fd,b,1)!=1)goto bad;aux=b[0];++pos;}
            if(gb_raw_seek(fd,16+off)||gb_raw_read(fd,b,kind?1:2)!=(kind?1:2))goto bad;
            target=kind==1?b[0]|((unsigned int)aux<<8):kind==2?aux|((unsigned int)b[0]<<8):b[0]|((unsigned int)b[1]<<8);
            if(target<0xd000u||target-0xd000u>mem||gb_raw_seek(fd,pos))goto bad;
        }
    }else if(b[3]==4){
        if(mode>3||(mode==2&&banks!=1)||((mode==1||mode==3)&&banks))goto bad;
        while(left){
            n=left>sizeof(b)?sizeof(b):left;
            if(gb_raw_read(fd,b,n)!=n)goto bad;
            left-=n;
        }
    }else goto bad;
    if(gb_raw_read(fd,b,1)!=0)goto bad;
    if(gb_raw_close(fd)||gb_publish(argv[1],argv[2])){
        puts("Install refused");return 1;
    }
    puts("Installed");return 0;
bad:
    gb_raw_close(fd);puts("Invalid GBX");return 1;
}
