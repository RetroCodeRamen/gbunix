/* Original GB/UNIX implementation of dirname, informed by FUZIX utility behavior.
 * Reference: https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/dirname.c
 * Not a verbatim upstream source port. */
#include <stdio.h>
#include <string.h>
int main(int argc,char **argv) {
    char *p; unsigned int n;
    if(argc!=2) { puts("dirname PATH"); return 2; }
    p=argv[1]; n=strlen(p);
    while(n>1 && p[n-1]=='/') n--;
    while(n && p[n-1]!='/') n--;
    if(!n) { puts("."); return 0; }
    while(n>1 && p[n-1]=='/') n--;
    p[n]=0; puts(p); return 0;
}
