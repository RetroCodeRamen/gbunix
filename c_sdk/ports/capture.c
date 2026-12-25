/* GB/UNIX native console capture; not an upstream FUZIX port. */
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
int main(int argc,char **argv) {
    int fd,n; char line[40];
    if(argc!=2) { puts("capture FILE"); return 2; }
    fd=open(argv[1],O_WRONLY|O_CREAT); if(fd==-1) return 2;
    if(truncate(fd)==-1) { close(fd); return 2; }
    puts("B+START ends input");
    while(1) { n=read(0,line,40); if(n==0) break; if(n==-1 || write(fd,line,n)!=n) { close(fd); return 2; } }
    close(fd); puts("Saved."); return 0;
}
