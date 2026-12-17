/* Tests current GBUFS through its public ABI; full-pool test on an empty pool. */
#include "unistd.h"
#include "process.h"
static unsigned char b[252];
static const char *const names[]={"/home/hwtest.a","/home/hwtest.b"};
static unsigned char pattern(unsigned int block,unsigned int i){return (unsigned char)(((block<<3)+(block<<2)+block)^(block>>3)^i^(i>>3));}
int main(void){
 int fd,i,j,n,part,ok=1;unsigned int block,base=0,blocks;
 int used=storage_used();
 /* The named inline scratch file can be reused. Never reset the running kernel. */
 fd=gb_raw_create("/home/hwtest.i");if(fd<0)return 5;
 if(gb_raw_truncate(fd)){gb_raw_close(fd);return 5;}
 for(i=0;i<47;i++)b[i]=i^0x55;
 if(gb_raw_write(fd,b,47)!=47||gb_raw_seek(fd,0)||gb_raw_read(fd,b,47)!=47){gb_raw_close(fd);return 5;}
 for(i=0;i<47;i++)if(b[i]!=(i^0x55))ok=0;
 if(gb_raw_close(fd))ok=0;
 if(!ok)return 5;
 if(used!=0||gb_raw_resolve(names[0])>=0||gb_raw_resolve(names[1])>=0)return 4;
 for(part=0;part<2;part++){
  blocks=part?110:130;fd=gb_raw_create(names[part]);if(fd<0)return 3;
  for(block=0;block<blocks;block++){
   for(j=0;j<2;j++){for(i=0;i<252;i++)b[i]=pattern(base+block,j*252+i);if(!part&&!block&&!j){n=gb_raw_write(fd,b,47);if(n==47)n+=gb_raw_write(fd,b+47,205);}else n=gb_raw_write(fd,b,252);if(n!=252){gb_raw_close(fd);return 3;}}
  }
  if(gb_raw_close(fd))return 3;base+=blocks;
 }
 if(storage_used()!=240)ok=0;
 base=0;
 for(part=0;part<2;part++){
  blocks=part?110:130;fd=gb_raw_open(names[part]);if(fd<0)return 3;
  for(block=0;block<blocks;block++){
   for(j=0;j<2;j++){if(gb_raw_read(fd,b,252)!=252){gb_raw_close(fd);return 3;}for(i=0;i<252;i++)if(b[i]!=pattern(base+block,j*252+i))ok=0;}
  }
  if(gb_raw_read(fd,b,1)!=0||gb_raw_seek(fd,47)||gb_raw_read(fd,b,1)!=1||b[0]!=pattern(base,47))ok=0;
  if(gb_raw_close(fd))ok=0;base+=blocks;
 }
 /* Exhaustion and reclaim checks: inline writes still work with full pool. */
 fd=gb_raw_create("/home/hwtest.x");if(fd<0)return 3;for(i=0;i<48;i++)b[i]=i;if(gb_raw_write(fd,b,47)!=47||gb_raw_write(fd,b+47,1)!=-1||gb_raw_close(fd))ok=0;
 fd=gb_raw_open(names[0]);if(fd<0)return 3;if(gb_raw_truncate(fd)||gb_raw_close(fd)||storage_used()!=111)ok=0;
 fd=gb_raw_open(names[1]);if(fd<0)return 3;if(gb_raw_truncate(fd)||gb_raw_close(fd)||storage_used()!=2)ok=0;
 return ok?0:3;
}
