/* GB/UNIX adaptation of FUZIX cmp, Copyright (c) 1993 by David I. Bell.
 * Permission is granted to use, distribute, or modify this source,
 * provided that this copyright notice remains intact.
 * https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/cmp.c
 * Adapted: smaller buffers, no stat/inodes, byte offset zero-based,
 * explicit read-error handling, one file pair.
 */
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#ifdef __SDCC
static char left[128],right[128];
#endif
int main(int argc,char **argv) {
    int a,b,na,nb;
    unsigned int i, pos=0;
#ifndef __SDCC
    char left[128],right[128];
#endif
    if(argc!=3) { puts("cmp FILE FILE"); return 2; }
    a=open(argv[1],O_RDONLY); if(a==-1) { puts("Cannot open first"); return 2; }
    b=open(argv[2],O_RDONLY); if(b==-1) { close(a); puts("Cannot open second"); return 2; }
    while(1) {
        na=read(a,left,128); nb=read(b,right,128);
        if(na==-1 || nb==-1) { close(a); close(b); puts("Read error"); return 2; }
        i=0;
        while(i<(unsigned int)na && i<(unsigned int)nb) {
            if(left[i]!=right[i]) { print("Differ at byte "); print_uint(pos+i); putchar('\n'); close(a); close(b); return 1; }
            i++;
        }
        if(na!=nb) { puts("Different lengths"); close(a); close(b); return 1; }
        if(!na) break;
        pos+=na;
    }
    close(a); close(b); puts("Files are identical"); return 0;
}
