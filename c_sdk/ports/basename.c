/* Original GB/UNIX implementation of basename, informed by FUZIX utility behavior.
 * Reference: https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/basename.c
 * Not a verbatim upstream source port. */
#include <stdio.h>
#include <string.h>
int main(int argc,char **argv) {
    char *p,*base; unsigned int n,k;
    if(argc!=2 && argc!=3) { puts("basename PATH [SUF]"); return 2; }
    p=argv[1]; n=strlen(p);
    while(n>1 && p[n-1]=='/') p[--n]=0;
    base=p;
    while(*p) { if(*p=='/' && p[1]) base=p+1; p++; }
    if(argc==3) { n=strlen(base); k=strlen(argv[2]); if(k<n && !strcmp(base+n-k,argv[2])) base[n-k]=0; }
    puts(base); return 0;
}
