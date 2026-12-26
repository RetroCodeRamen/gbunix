#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
int main(void) {
 char b[600]; int f; unsigned int i;
 f=open("/home/cblock",O_RDWR|O_CREAT); if(f==-1) return 2;
 for(i=0;i<600;i++) b[i]=i;
 if(write(f,b,600)!=600) return 2;
 if(seek(f,0)==-1) return 2;
 if(read(f,b,600)!=600) return 2;
 for(i=0;i<600;i++) if(b[i]!=(char)i) return 2;
 close(f); puts("600 bytes OK"); return 0;
}
