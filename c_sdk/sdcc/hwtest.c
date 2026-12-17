/* On-device self-test dashboard. Run only in the dedicated diagnostic image. */
#include "gbunix.h"
#include "process.h"
#include "memory.h"
#include "unistd.h"
#include "diag_edges.h"
static unsigned char b[32],results[12],fail,skip,pass;
static const char *const names[]={"ROM banks","Factory VFS","PROC access","DEV null/zero","FD limits","WRAM lease","Task/IPC","Timer sleep","GBUFS data","SRAM banks","LCD palettes","Joypad"};
static void text(unsigned char y,unsigned char x,const char *s){while(*s&&x<20)gb_cell(y,x++,*s++);}
static void show(void){
 unsigned char i;
 gb_clear();gb_rowcolor(0,1);text(0,0,"GB/UNIX HW TEST");
 for(i=0;i<12;i++){text(i+2,0,names[i]);text(i+2,15,results[i]==1?"PASS":results[i]==2?"FAIL":results[i]==3?"SKIP":"....");gb_rowcolor(i+2,results[i]==1?3:results[i]==2?5:results[i]==3?4:0);}
 text(14,0,"PASS ");gb_cell(14,5,'0'+(pass>=10));gb_cell(14,6,'0'+(pass>=10?pass-10:pass));
 text(14,8,"FAIL ");gb_cell(14,13,'0'+(fail>=10));gb_cell(14,14,'0'+(fail>=10?fail-10:fail));
 text(15,0,"SKIP ");gb_cell(15,5,'0'+(skip>=10));gb_cell(15,6,'0'+(skip>=10?skip-10:skip));
 text(16,0,"A:LCD OK B:LCD BAD");text(17,0,"START: skip / exit");gb_refresh();
}
static void result(unsigned char i,int v){results[i]=v; if(v==1)pass++;else if(v==2)fail++;else skip++;show();}
static int rom(void){
 unsigned char i;
 if(gb_rom_read(0,0x104,b,4)!=4||b[0]!=0xce||b[1]!=0xed||b[2]!=0x66||b[3]!=0x66)return 0;
 if(gb_rom_read(2,0,b,4)!=4||b[0]!='R'||b[1]!='F'||b[2]!='S'||b[3]!='1')return 0;
 /* Verify exact expected bytes at every bank boundary using build-generated samples. */
 for(i=0;i<DIAG_BANKS-1;i++){
  if(gb_rom_read(i,16380,b,8)!=8)return 0;
  if(b[0]!=diag_edge[i][0]||b[1]!=diag_edge[i][1]||b[2]!=diag_edge[i][2]||b[3]!=diag_edge[i][3]||b[4]!=diag_edge[i][4]||b[5]!=diag_edge[i][5]||b[6]!=diag_edge[i][6]||b[7]!=diag_edge[i][7])return 0;
 }
 return gb_rom_read(DIAG_BANKS,0,b,1)==-1;
}
static int readtag(const char *p,const char *tag,unsigned char n){
 int fd=gb_raw_open(p),ok;unsigned char i;
 if(fd<0)return 0;ok=gb_raw_read(fd,b,n)==n;
 for(i=0;i<n;i++)if(b[i]!=tag[i])ok=0;
 if(gb_raw_close(fd))ok=0;return ok;
}
static int dev(void){
 int fd=gb_raw_open("/dev/zero"),ok;unsigned char i;
 if(fd<0)return 0;ok=gb_raw_read(fd,b,32)==32;
 for(i=0;i<32;i++)if(b[i])ok=0;
 if(gb_raw_write(fd,b,32)!=32||gb_raw_close(fd))ok=0;
 fd=gb_raw_open("/dev/null");if(fd<0)return 0;
 if(gb_raw_read(fd,b,32)!=0||gb_raw_write(fd,b,32)!=32||gb_raw_close(fd))ok=0;
 return ok;
}
static int fds(void){
 int a[4],i,ok=1;for(i=0;i<4;i++){a[i]=gb_raw_open("/proc/cpuinfo");if(a[i]<0)ok=0;}
 if(gb_raw_open("/proc/cpuinfo")!=-1)ok=0;
 for(i=0;i<4;i++)if(a[i]>=0&&gb_raw_close(a[i]))ok=0;
 return ok;
}
static int lease(void){
 int p=bank_alloc(),ok=1;unsigned char i;
 if(p!=5)return 0;
 for(i=0;i<32;i++)b[i]=i^0xa5;
 if(bank_write(p,4064,b,32)!=32||bank_alloc()!=-1)ok=0;
 for(i=0;i<32;i++)b[i]=0;
 if(bank_read(p,4064,b,32)!=32||mem_info(8)!=1)ok=0;
 for(i=0;i<32;i++)if(b[i]!=(i^0xa5))ok=0;
 if(bank_read(p,4095,b,2)!=-1||bank_free(p)||mem_info(5)!=MEM_FREE)ok=0;
 return ok;
}
int main(void){
 int p,q,r,ok,t,k;
 if(proc_info(0,PROC_PERSISTENT)==1){gb_puts("Run bgstop first.");return 1;}
 show();
 result(0,rom()?1:2);
 result(1,readtag("/usr/bin/hello","GBX",3)&&gb_raw_canwrite("/usr/bin/hello")==0?1:2);
 result(2,readtag("/proc/cpuinfo","CPU: SM83",9)&&readtag("/proc/meminfo","WRAM:",5)&&gb_raw_canwrite("/proc/cpuinfo")==0?1:2);
 result(3,dev()?1:2);result(4,fds()?1:2);result(5,lease()?1:2);
 p=spawn("/usr/bin/diagpeer");q=spawn("/usr/bin/diagpeer");r=spawn("/usr/bin/diagpeer");
 ok=p==2&&q==3&&r==4;
 if(ok){ok=send(p,21)==0&&send(q,22)==0&&send(r,23)==0;if(ok){yield();if(waitpid(p)!=22||waitpid(q)!=23||waitpid(r)!=24)ok=0;}else{proc_kill(p);proc_kill(q);proc_kill(r);}}
 else{if(p>1)proc_kill(p);if(q>1)proc_kill(q);if(r>1)proc_kill(r);}
 result(6,ok?1:2);
 t=proc_info(0,PROC_TICKS);ok=sleep_ticks(8)==0&&proc_info(0,PROC_TICKS)!=t;result(7,ok?1:2);
 text(16,0,"Testing SRAM...     ");text(17,0,"Do not power off    ");gb_refresh();p=spawn("/usr/bin/diagdisk");
 if(p<0){result(8,2);result(9,2);}
 else {t=waitpid(p);result(8,t<0?2:(t&4)?3:((t&1)?2:1));result(9,t<0?2:(t&4)?3:((t&2)?2:1));}
 /* visual verification is explicitly manual */
 for(k=0;k<8;k++){gb_cell(1,k*2,'0'+k);gb_cellcolor(1,k*2,k);gb_cell(1,k*2+1,'#');gb_cellcolor(1,k*2+1,k);}gb_refresh();
 do{k=poll_key();}while(!(k&(GB_A|GB_B|GB_START)));
 result(10,k&GB_A?1:k&GB_B?2:3);
 text(16,0,"Press all 8 buttons ");text(17,0,"Press START last    ");gb_refresh();
 /* START is a normal input bit; collect all eight rising edges, or START ends early. */
 t=0;do{k=poll_key();t|=k;if(k){for(r=0;r<8;r++)gb_cell(1,r*2,(t&(1<<r))?'*':'-');gb_refresh();}}while(!(k&GB_START)&&t!=255);
 result(11,t==255?1:3);text(16,0,fail?"TESTS FAILED        ":skip?"DONE; SOME SKIPPED  ":"ALL TESTS PASSED    ");text(17,0,"B: return to shell  ");gb_refresh();
 do{k=poll_key();}while(!(k&GB_B));return fail?1:0;
}
