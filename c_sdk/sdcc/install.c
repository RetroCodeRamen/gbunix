/* Validate a complete staged GBX before atomic publication. */
#include "gbunix.h"
#include "gbsys.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static unsigned char b[64];
/* FD is just after first 8 bytes. end bounds an individual GBX6 member. */
static int member(int fd,unsigned int base,unsigned int end,unsigned char seg){
    unsigned int payload=b[4]|((unsigned int)b[5]<<8),left=payload,banks=b[6],mode=b[7];
    unsigned int mem,count,off,next=0,pos,target,kind,start;
    unsigned char aux=0,reloc=mode&128,version=b[3];
    int n;
    if(memcmp(b,"GBX",3)||!left||left>24576u||banks!=((left-1)>>12))return -1;
    if(seg&&(version!=5||!reloc||banks||(mode&127)>1))return -1;
    if(version==5){
        mode&=127;
        if(mode>3||(reloc&&(banks||mode==2))||(mode==2&&banks!=1)||((mode==1||mode==3)&&banks))return -1;
        if(end-base<16||payload>end-base-16)return -1;
        /* byte 14 (b[6]): system-call ABI, 0 (ABI 5) or GB_SYSCALL_ABI */
        if(gb_raw_read(fd,b,8)!=8||b[2]||b[3]||(b[6]&&b[6]!=GB_SYSCALL_ABI)||b[7])return -1;
        mem=b[0]|((unsigned int)b[1]<<8);count=b[4]|((unsigned int)b[5]<<8);
        if(mem>4096u||mem<(banks?4096u:payload)||count>payload||(!reloc&&count))return -1;
        start=base+16;pos=start+payload;
        while(left){
            n=left>sizeof(b)?sizeof(b):left;
            if(gb_raw_read(fd,b,n)!=n)return -1;
            left-=n;
        }
        while(count--){
            if(end-pos<2||gb_raw_read(fd,b,2)!=2)return -1;
            off=b[0]|((unsigned int)(b[1]&63)<<8);kind=b[1]>>6;pos+=2;
            if(kind==3||off<next||off>=payload||(!kind&&off+1>=payload))return -1;
            next=off+(kind?1:2);
            if(kind){if(pos==end||gb_raw_read(fd,b,1)!=1)return -1;aux=b[0];++pos;}
            if(gb_raw_seek(fd,start+off)||gb_raw_read(fd,b,kind?1:2)!=(kind?1:2))return -1;
            target=kind==1?b[0]|((unsigned int)aux<<8):kind==2?aux|((unsigned int)b[0]<<8):b[0]|((unsigned int)b[1]<<8);
            if(target<0xd000u||target-0xd000u>mem||gb_raw_seek(fd,pos))return -1;
        }
        if(seg&&pos!=end)return -1;
    }else if(version==4){
        if(mode>3||(mode==2&&banks!=1)||((mode==1||mode==3)&&banks))return -1;
        while(left){
            n=left>sizeof(b)?sizeof(b):left;
            if(gb_raw_read(fd,b,n)!=n)return -1;
            left-=n;
        }
    }else return -1;
    return 0;
}
int main(int argc,char **argv){
    int fd,raw=0;unsigned int pos=8,size,end;
    unsigned char count;
    if(argc==4&&!strcmp(argv[1],"-r")){raw=1;++argv;--argc;}
    if(argc!=3||!strcmp(argv[1],argv[2])){puts("install [-r] SRC DST");return 2;}
    if(!raw){
        fd=gb_raw_open(argv[1]);if(fd<0){puts("Open failed");return 1;}
        if(gb_raw_read(fd,b,8)!=8||memcmp(b,"GBX",3))goto bad;
        if(b[3]==6){
            count=b[4];if(count<2||count>6||b[5]||b[6]||b[7])goto bad;
            while(count--){
                if(pos>65533u||gb_raw_read(fd,b,2)!=2)goto bad;
                pos+=2;size=b[0]|((unsigned int)b[1]<<8);
                if(size<16||size>65535u-pos)goto bad;
                end=pos+size;
                if(gb_raw_read(fd,b,8)!=8||member(fd,pos,end,1))goto bad;
                pos=end;
            }
        }else if(member(fd,0,65535u,0))goto bad;
        if(gb_raw_read(fd,b,1)!=0)goto bad;
        if(gb_raw_close(fd))goto refused;
    }
    if(gb_publish(argv[1],argv[2]))goto refused;
    puts("Installed");return 0;
bad:
    gb_raw_close(fd);puts("Invalid GBX");return 1;
refused:
    puts("Install refused");return 1;
}
