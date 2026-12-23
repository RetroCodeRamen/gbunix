/* Exact bytes. Batch redirected file writes without delaying console output.
 * C-039: a leading "-v " is display mode, used by the G-Shell built-in name:
 * non-printable bytes except line feed become '.', a refused open prints
 * "open failed", and a final line feed ends console output. */
#include <unistd.h>
#include "shell_args.h"
#include "streams.h"
static unsigned char buf[64];
int main(void){
    const char *s=shell_args();
    int fd=-1,out=stream_output_fd(),c,n,i;unsigned char v=0;
    if(s[0]=='-' && s[1]=='v' && (s[2]==' ' || !s[2])){
        v=1;s+=2;while(*s==' ')++s;
    }
    if(*s){
        if(gb_raw_resolve(s)==gb_raw_resolve("/dev/zero") || (fd=gb_raw_open(s))<0){
            if(v)gb_puts("open failed\n");
            return 2;
        }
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
        if(v)for(i=0;i<n;++i)if(buf[i]!=10 && (buf[i]<32 || buf[i]>126))buf[i]='.';
        if(out>=0){
            if(gb_raw_write(out,buf,n)!=n){n=-1;break;}
        }else for(i=0;i<n;++i)gb_putc(buf[i]);
    }
    if(fd>=0)gb_raw_close(fd);
    if(v && out<0)gb_putc(10);
    return n<0?2:0;
}
