/* On-device storage trace. All report data stays in WRAM until B exits. */
#include "gbunix.h"
#include "unistd.h"
#include "process.h"
#define SEL (*(volatile unsigned char *)0x4000u)
#define LO (*(volatile unsigned char *)0xbdffu)
#define HI (*(volatile unsigned char *)0xbfffu)
static unsigned char orig[32],seen[32],b[48],banks;
static unsigned char rb,rawerr,restoreerr,phase,part,block,fsstatus;
static unsigned int addr,expected,actual,offset;
static const char *const paths[]={"/home/trace.a","/home/trace.b"};
static const char *const ops[]={"none","create","truncate","write","seek","read","compare","EOF","close","count","full write","full read","full compare","full count","full seek","full close","full reclaim","full exhaust","worker"};
static void text(unsigned char y,unsigned char x,const char *s){
 while(*s&&x<20)gb_cell(y,x++,*s++);
}
static void hex(unsigned char y,unsigned char x,unsigned int v,unsigned char n){
 static const char digits[]="0123456789ABCDEF";
 while(n){--n;gb_cell(y,x+n,digits[v&15]);v>>=4;}
}
static void show(unsigned char page){
 unsigned char i,j;
 gb_clear();gb_rowcolor(0,1);text(0,0,page?"GB/UNIX FS TRACE":"GB/UNIX SRAM TRACE");
 if(!page){
  text(1,0,"BANKS:");hex(1,7,banks,2);text(1,10,"hex");
  for(j=0;j<2;j++){
   text(2+j*4,0,j?"BFFF expected A0-AF":"BDFF expected 50-5F");
   for(i=0;i<8;i++){if(i<banks)hex(3+j*4,2*i,seen[j*16+i],2);else text(3+j*4,2*i,"--");if(i+8<banks)hex(4+j*4,2*i,seen[j*16+8+i],2);else text(4+j*4,2*i,"--");}
  }
  text(10,0,rawerr?"RAW FAIL":"RAW PASS");gb_rowcolor(10,rawerr?5:3);
  text(11,0,"BANK:");hex(11,6,rb,2);text(11,10,"ADDR:");hex(11,15,addr,4);
  text(12,0,"EXP:");hex(12,4,expected,2);text(12,8,"GOT:");hex(12,12,actual,2);
  text(13,0,"RESTORE:");text(13,9,restoreerr?"FAIL":"PASS");
  text(15,0,"Raw tags; photo 1/2");
 }else{
  text(1,0,"Inline:");text(1,9,fsstatus==2?"FAIL":"PASS");
  text(2,0,"Pool:");text(2,9,fsstatus==3?"PASS":fsstatus==4?"FAIL":"SKIP");
  text(4,0,"OP:");text(4,4,ops[phase]);
  text(5,0,"FILE:");hex(5,6,part,2);text(5,10,"BLK:");hex(5,15,block,2);
  text(6,0,"OFFSET:");hex(6,8,offset,4);
  text(7,0,"EXPECTED:");hex(7,10,expected,4);
  text(8,0,"ACTUAL:");hex(8,10,actual,4);
  text(9,0,"BANK:");hex(9,6,block?1+((block-1)>>4):0,2);
  text(11,0,"USED BLOCKS:");hex(11,13,storage_used(),2);
  text(13,0,"All values hex.");
  text(15,0,"FS result; photo 2/2");
 }
 text(16,0,"A/RIGHT: next page");text(17,0,"B: exit");gb_refresh();
}
static void raw(void){
 unsigned char i,v,e;
 /* Raw mapper use must not be preempted (M2d): IME off until bank 0. */
 __asm__("di");
 for(i=0;i<banks;i++){SEL=i;orig[i]=LO;orig[16+i]=HI;}
 for(i=0;i<banks;i++){SEL=i;LO=0x50+i;HI=0xa0+i;}
 for(i=0;i<banks;i++){
  SEL=i;seen[i]=LO;seen[16+i]=HI;
  for(v=0;v<2;v++){e=(v?0xa0:0x50)+i;if(!rawerr&&seen[16*v+i]!=e){rawerr=1;rb=i;addr=v?0xbfff:0xbdff;expected=e;actual=seen[16*v+i];}}
 }
 for(i=0;i<banks;i++){SEL=i;LO=orig[i];HI=orig[16+i];}
 for(i=0;i<banks;i++){SEL=i;if(LO!=orig[i]||HI!=orig[16+i])restoreerr=1;}
 SEL=0;__asm__("ei");
}
/* Separate raw failure record retained while filesystem runs. */
static unsigned int rawaddr,rawexp,rawgot;
static int ck(unsigned char op,int want,int got){
 if(want==got)return 1;
 phase=op;expected=want;actual=got;return 0;
}
static int inline_test(void){
 int fd,i,used=storage_used();
 fd=gb_raw_create("/home/trace.i");
 if(fd<0){ck(1,0,fd);return 0;}
 if(!ck(2,0,gb_raw_truncate(fd)))goto bad;
 for(i=0;i<47;i++)b[i]=i^0x55;
 if(!ck(3,47,gb_raw_write(fd,b,47)))goto bad;
 if(!ck(4,0,gb_raw_seek(fd,0)))goto bad;
 if(!ck(5,47,gb_raw_read(fd,b,47)))goto bad;
 for(i=0;i<47;i++){offset=i;if(!ck(6,i^0x55,b[i]))goto bad;}
 offset=47;if(!ck(7,0,gb_raw_read(fd,b,1)))goto bad;
 if(!ck(8,0,gb_raw_close(fd)))return 0;
 return ck(9,used,storage_used());
 bad:gb_raw_close(fd);return 0;
}
static int full_test(void){
 unsigned char i,m[9];int pid=spawn("/usr/bin/tracepool"),v;
 if(pid<0){phase=18;actual=pid;return 0;}
 for(i=0;i<9;i++){
  while((v=recv())<0){if(proc_info(pid,PROC_STATE)==0){phase=18;actual=0xffff;return 0;}yield();}
  m[i]=v;
 }
 phase=m[0];part=m[1];block=m[2];offset=m[3]|((unsigned int)m[4]<<8);
 expected=m[5]|((unsigned int)m[6]<<8);actual=m[7]|((unsigned int)m[8]<<8);
 return waitpid(pid)==0;
}
int main(void){
 unsigned char page=0;int key;
 if(proc_info(0,PROC_PERSISTENT)==1){gb_puts("Run bgstop first.");return 1;}
 gb_clear();text(0,0,"GB/UNIX STORAGE");text(2,0,"Testing raw SRAM...");gb_refresh();
 banks=1+(storage_capacity()>>4);raw();rawaddr=addr;rawexp=expected;rawgot=actual;
 phase=0;part=0;block=0;offset=0;expected=actual=0;
 fsstatus=inline_test()?1:2;
 if(fsstatus==1){
  if(rawerr||restoreerr||!storage_capacity()||storage_used()!=0||gb_raw_resolve(paths[0])>=0||gb_raw_resolve(paths[1])>=0)fsstatus=5;
  else{gb_clear();text(0,0,"GB/UNIX STORAGE");text(2,0,"Testing full pool");text(3,0,"Do not power off");gb_refresh();fsstatus=full_test()?3:4;}
 }
 /* Successful/skipped stages must not display stale success offsets. */
 if(!phase){part=block=0;offset=expected=actual=0;}
 for(;;){
  unsigned int e=expected,a=actual;
  if(!page){addr=rawaddr;expected=rawexp;actual=rawgot;}
  show(page);expected=e;actual=a;
  do{key=poll_key();if(!key)yield();}while(!key);if(key&GB_B)break;
  if(key&(GB_A|GB_RIGHT|GB_LEFT))page^=1;
 }
 return (rawerr||restoreerr||fsstatus==2||fsstatus==4)?1:0;
}
