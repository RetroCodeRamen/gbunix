#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    int fd;
    char *buf=malloc(16);
    if (!buf) return 2;
    fd=open("/home/cfile.bin",O_RDWR|O_CREAT);
    if(fd==-1) return 2;
    if(truncate(fd)==-1) return 2;
    buf[0]='A'; buf[1]=0; buf[2]='B';
    if(write(fd,buf,3)!=3) return 2;
    if(seek(fd,0)==-1) return 2;
    if(read(fd,buf,3)!=3) return 2;
    if(buf[0]!='A' || buf[1]!=0 || buf[2]!='B') return 2;
    if(read(fd,buf,1)!=0) return 2;
    close(fd);
    puts("C binary I/O OK");
    return 0;
}
