/* Full pool trace worker: sends first failure as a fixed nine-byte message. */
#include "unistd.h"
#include "process.h"
static unsigned char b[252],phase,part,block;
static unsigned int offset,expected,actual;
static const char *const paths[]={"/home/trace.a","/home/trace.b"};
static unsigned char pattern(unsigned int bl,unsigned int i){return (unsigned char)(((bl<<3)+(bl<<2)+bl)^(bl>>3)^i^(i>>3));}
static int ck(unsigned char op,int want,int got){
 if(want==got)return 1;
 phase=op;expected=want;actual=got;return 0;
}
static int full_test(void){
 int fd,i,j;unsigned int bl,base=0,limit,cap=storage_capacity(),first=cap>130?130:cap;
 for(part=0;part<(cap>130?2:1);part++){
  limit=part?cap-first:first;offset=0;block=base+1;
  fd=gb_raw_create(paths[part]);if(fd<0){ck(1,0,fd);return 0;}
  for(bl=0;bl<limit;bl++){
   block=base+bl+1;
   for(j=0;j<2;j++){
    for(i=0;i<252;i++)b[i]=pattern(base+bl,j*252+i);
    if(!ck(10,252,gb_raw_write(fd,b,252)))goto bad;
    offset+=252;
   }
  }
  if(!ck(15,0,gb_raw_close(fd)))return 0;
  base+=limit;
 }
 if(!ck(13,cap,storage_used()))return 0;
 base=0;
 for(part=0;part<(cap>130?2:1);part++){
  limit=part?cap-first:first;offset=0;block=base+1;
  fd=gb_raw_open(paths[part]);if(fd<0){ck(1,0,fd);return 0;}
  for(bl=0;bl<limit;bl++){
   block=base+bl+1;
   for(j=0;j<2;j++){
    if(!ck(11,252,gb_raw_read(fd,b,252)))goto bad;
    for(i=0;i<252;i++){if(!ck(12,pattern(base+bl,j*252+i),b[i])){offset+=i;goto bad;}}
    offset+=252;
   }
  }
  if(!ck(7,0,gb_raw_read(fd,b,1)))goto bad;
  if(!ck(15,0,gb_raw_close(fd)))return 0;
  base+=limit;
 }
 /* Check that the full pool rejects inline promotion without consuming data. */
 fd=gb_raw_create("/home/trace.x");if(fd<0){ck(1,0,fd);return 0;}
 offset=0;if(!ck(3,47,gb_raw_write(fd,b,47)))goto bad;
 offset=47;if(!ck(17,-1,gb_raw_write(fd,b,1)))goto bad;
 if(!ck(8,0,gb_raw_close(fd)))return 0;
 for(part=0;part<(cap>130?2:1);part++){
  fd=gb_raw_open(paths[part]);if(fd<0){ck(1,0,fd);return 0;}
  if(!ck(16,0,gb_raw_truncate(fd)))goto bad;
  if(!ck(15,0,gb_raw_close(fd)))return 0;
  if(!ck(13,part?2:cap-first+1,storage_used()))return 0;
 }
 return 1;
 bad:gb_raw_close(fd);return 0;
}
static void msg(unsigned char v){while(send(1,v)<0)yield();}
int main(void){
 int ok; if(getpid()!=2)return 1; ok=full_test();
 if(ok){phase=part=block=0;offset=expected=actual=0;}
 msg(phase);msg(part);msg(block);msg(offset);msg(offset>>8);msg(expected);msg(expected>>8);msg(actual);msg(actual>>8);
 return ok?0:1;
}
