#include "gbunix.h"
#include "streams.h"
#include <stdio.h>
static char entry[GB_NAME_MAX+2],path[256];
int main(void){
    int p=255,i=255,n;
    do{
        p=dir_next(-1,p,entry);
        if(p<0){if(i==255)puts("/");return i==255?0:2;}
        n=0;while(entry[n])++n;
        if(n>=i)return 2;
        while(n)path[--i]=entry[--n];
        path[--i]='/';
    }while(p!=255);
    puts(path+i);return 0;
}
