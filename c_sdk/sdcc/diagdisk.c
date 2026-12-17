/* Tests current GBUFS through its public ABI; full-pool test on an empty pool. */
#include "unistd.h"
#include "process.h"
static unsigned char b[252];
static const char *const names[]={"/home/hwtest.a","/home/hwtest.b"};
static unsigned char pattern(unsigned int block,unsigned int i){return (unsigned char)(((block<<3)+(block<<2)+block)^(block>>3)^i^(i>>3));}
int main(void){
 int fd,i,j,n,part,err=0;unsigned int block,base=0,blocks,cap=storage_capacity(),first=cap>130?130:cap;
 if(!cap)return 0xfe;
 if(storage_used()!=0||gb_raw_resolve(names[0])>=0||gb_raw_resolve(names[1])>=0)return 0xfe;
 for(part=0;part<(cap>130?2:1);part++){
  blocks=part?cap-first:first;fd=gb_raw_create(names[part]);if(fd<0)return 0xe1;
  for(block=0;block<blocks;block++){
   for(j=0;j<2;j++){for(i=0;i<252;i++)b[i]=pattern(base+block,j*252+i);if(!part&&!block&&!j){n=gb_raw_write(fd,b,47);if(n==47)n+=gb_raw_write(fd,b+47,205);}else n=gb_raw_write(fd,b,252);if(n!=252){gb_raw_close(fd);return 0x10+((base+block)>>4)+1;}}
  }
  if(gb_raw_close(fd))return 0xe2;base+=blocks;
 }
 if(storage_used()!=cap)return 0xe3;
 base=0;
 for(part=0;part<(cap>130?2:1);part++){
  blocks=part?cap-first:first;fd=gb_raw_open(names[part]);if(fd<0)return 0xe4;
  for(block=0;block<blocks;block++){
   for(j=0;j<2;j++){if(gb_raw_read(fd,b,252)!=252){gb_raw_close(fd);return 0x20+((base+block)>>4)+1;}for(i=0;i<252;i++)if(b[i]!=pattern(base+block,j*252+i)&&!err)err=0x30+((base+block)>>4)+1;}
  }
  if(!err&&(gb_raw_read(fd,b,1)!=0||gb_raw_seek(fd,47)||gb_raw_read(fd,b,1)!=1||b[0]!=pattern(base,47)))err=0xe5;
  if(gb_raw_close(fd)&&!err)err=0xe6;base+=blocks;
 }
 /* Exhaustion and reclaim checks: inline writes still work with full pool. */
 fd=gb_raw_create("/home/hwtest.x");if(fd<0)return 0xe7;for(i=0;i<48;i++)b[i]=i;if(gb_raw_write(fd,b,47)!=47||gb_raw_write(fd,b+47,1)!=-1||gb_raw_close(fd))if(!err)err=0xe8;
 fd=gb_raw_open(names[0]);if(fd<0)return 0xe9;if(gb_raw_truncate(fd)||gb_raw_close(fd)||storage_used()!=cap-first+1)if(!err)err=0xea;
 if(cap<=130)return err;
 fd=gb_raw_open(names[1]);if(fd<0)return 0xeb;if(gb_raw_truncate(fd)||gb_raw_close(fd)||storage_used()!=2)if(!err)err=0xec;
 return err;
}
