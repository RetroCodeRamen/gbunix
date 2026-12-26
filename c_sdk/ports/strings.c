/* Original GB/UNIX utility: print ASCII runs of at least four bytes. */
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
int main(int argc,char **argv) {
    char buf[128],first[4],ch; int fd,r,i,j,n=0;
    if(argc!=2) { puts("strings FILE"); return 2; }
    fd=open(argv[1],O_RDONLY);
    if(fd==-1) return 2;
    while(1) {
        r=read(fd,buf,128);
        if(r==-1) { close(fd); return 2; }
        if(!r) break;
        i=0;
        while(i<r) {
            ch=buf[i++];
            if(ch>=32 && ch<=126) {
                if(n<4) {
                    first[n++]=ch;
                    if(n==4) {
                        j=0;
                        while(j<4) putchar(first[j++]);
                    }
                } else putchar(ch);
            } else {
                if(n==4) putchar(10);
                n=0;
            }
        }
    }
    if(n==4) putchar(10);
    close(fd);
    return 0;
}
