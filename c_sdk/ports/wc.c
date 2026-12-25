/* GB/UNIX adaptation of the public-domain FUZIX wc (David L. Messer,
 * heavily modified by Andy Tanenbaum; released to public domain 1986-02-10).
 * https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/wc.c
 * Adapted for file or stream input, unsigned 16-bit counts (one file <=64512 B),
 * buffered reading, whitespace-delimited words and correct EOF word count.
 */
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <ctype.h>
#ifdef __SDCC
static char buf[128];
#endif
int main(int argc,char **argv) {
#ifndef __SDCC
    char buf[128];
#endif
    int fd; int got; unsigned int i; int inword=0;
    unsigned int lines=0,words=0,bytes=0;
    if (argc!=1 && argc!=2) { puts("wc FILE"); return 2; }
    if(argc==1) fd=0; else fd=open(argv[1],O_RDONLY);
    if(fd==-1) { puts("Cannot open file"); return 2; }
    while(1) {
        got=read(fd,buf,128);
        if(got==-1) { close(fd); puts("Read error"); return 2; }
        if(!got) break;
        for(i=0;i<(unsigned int)got;i++) {
            bytes++;
            if(buf[i]=='\n' || buf[i]=='\f') lines++;
            if(isspace(buf[i])) { inword=0; }
            else if(!inword) { words++; inword=1; }
        }
    }
    close(fd);
    print_uint(lines); putchar(' '); print_uint(words); putchar(' '); print_uint(bytes); putchar('\n');
    return 0;
}
