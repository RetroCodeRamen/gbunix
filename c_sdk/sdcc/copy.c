#include <stdio.h>
#include <unistd.h>
#include <string.h>
static unsigned char buf[255];
int main(int argc,char **argv){
    int a,b,n,m;
    if(argc!=3){puts("sdcp SRC DST");return 2;}
    if(!strcmp(argv[1],argv[2])){puts("Same path");return 2;}
    a=open(argv[1],O_RDONLY);if(a<0)return 2;
    /* Refuse any existing destination, including a different path to source. */
    if(gb_raw_resolve(argv[2])>=0){close(a);puts("Destination exists");return 2;}
    b=open(argv[2],O_WRONLY|O_CREAT);if(b<0){close(a);return 2;}
    while((n=read(a,buf,sizeof(buf)))>0){
        m=write(b,buf,n);
        if(m!=n){close(a);close(b);puts("Short write");return 2;}
    }
    close(a);close(b);
    if(n<0)return 2;
    puts("Copied.");return 0;
}
