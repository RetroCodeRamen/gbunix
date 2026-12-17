#include "unistd.h"
#include "process.h"
static unsigned char b[48];
int main(void){
 int fd,i,used=storage_used(),err=0;
 fd=gb_raw_create("/home/hwtest.i");if(fd<0)return 0xe1;
 if(gb_raw_truncate(fd))err=0xe2;
 for(i=0;i<47;i++)b[i]=i^0x55;
 if(!err&&gb_raw_write(fd,b,47)!=47)err=0xe3;
 if(!err&&gb_raw_seek(fd,0))err=0xe4;
 if(!err&&gb_raw_read(fd,b,47)!=47)err=0xe5;
 for(i=0;i<47;i++)if(!err&&b[i]!=(i^0x55))err=0xe6;
 if(!err&&gb_raw_read(fd,b,1)!=0)err=0xe7;
 if(gb_raw_close(fd)&&!err)err=0xe8;
 if(!err&&storage_used()!=used)err=0xe9;
 return err;
}
