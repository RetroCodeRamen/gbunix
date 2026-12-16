#include <stdio.h>
#include <string.h>
int main(void) {
    FILE *f; char buf[4];
    f=fopen("/home/stream.bin","wb"); if(!f) return 1;
    if(fwrite("A\0B",1,3,f)!=3) return 2;
    if(fclose(f)) return 3;
    f=fopen("/home/stream.bin","rb"); if(!f) return 4;
    if(fread(buf,1,3,f)!=3 || memcmp(buf,"A\0B",3)) return 5;
    if(fgetc(f)!=EOF || !feof(f) || ferror(f)) return 6;
    fclose(f); puts("FILE I/O OK"); return 0;
}
