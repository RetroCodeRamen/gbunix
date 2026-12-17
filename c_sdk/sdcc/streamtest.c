#include <stdio.h>
#include <string.h>
static char b[12];
int main(void){
    FILE *f=fopen("sdf.bin","wb");
    if(!f)return 1;
    if(fwrite("A\0B",1,3,f)!=3||fclose(f))return 2;
    f=fopen("sdf.bin","rb");
    if(!f)return 3;
    if(fread(b,1,3,f)!=3||memcmp(b,"A\0B",3))return 4;
    if(fgetc(f)!=EOF||!feof(f)||ferror(f))return 5;
    clearerr(f);if(feof(f)||fclose(f))return 6;
    puts("SDCC stream OK");return 0;
}
