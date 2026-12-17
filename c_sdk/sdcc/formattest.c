#include <stdio.h>
#include <string.h>
static char b[16];
int main(void){
    const char *fmt="%s %d %u %X %% %c";
    if(snprintf(b,5,"%s","abcdef")!=6||strcmp(b,"abcd"))return 1;
    if(snprintf(0,0,"%d",(int)-32768)!=6)return 2;
    if(printf(fmt,"C",(int)-32768,65535u,0xbeefu,'!')!=23)return 3;
    putchar('\n');
    return 0;
}
