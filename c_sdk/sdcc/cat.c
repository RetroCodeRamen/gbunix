/* Exact bytes. Batch redirected file writes without delaying console output. */
#include <unistd.h>
#include "shell_args.h"
#include "streams.h"
static unsigned char buf[64];
int main(void){
    const char *s=shell_args();
    int fd=-1,out=stream_output_fd(),c,n,i;
    if(*s){
        if(gb_raw_resolve(s)==gb_raw_resolve("/dev/zero"))return 2;
        fd=gb_raw_open(s);if(fd<0)return 2;
    }
    for(;;){
        if(fd>=0)n=gb_raw_read(fd,buf,sizeof(buf));
        else{
            n=0;
            while(n<64 && (c=gb_getchar())>=0){
                buf[n++]=c;
                if(out<0 && c==10)break;
            }
        }
        if(n<=0)break;
        if(out>=0){
            if(gb_raw_write(out,buf,n)!=n){n=-1;break;}
        }else for(i=0;i<n;++i)gb_putc(buf[i]);
    }
    if(fd>=0)gb_raw_close(fd);
    return n<0?2:0;
}
