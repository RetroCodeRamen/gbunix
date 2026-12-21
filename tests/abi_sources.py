"""Independently compiled SDCC programs for the ABI 6 gate (shared by
tests.test_abi_gate_native, tests.test_abi_gate_pyboy and
tools.benchmark_abi_expansion). Registered into preempt_sources.SRC."""
from tests.preempt_sources import SRC, COMMON, PROBE

# gprobe(id): BC=1357 DE=2468 HL=9ABC, A=id, CALL a local JP to the gate;
# records SP before/after and A F C B E D L H after the return.
GPROBE = r'''
static unsigned char gr[8];
static unsigned int gsp0, gsp1;
static void gprobe(unsigned char id) __naked {
	id;
__asm
	ld	hl, #2
	add	hl, sp
	ld	a, (hl)
	ld	bc, #0x1357
	ld	de, #0x2468
	ld	hl, #0x9abc
	ld	(_gsp0), sp
	call	00003$
	ld	(_gsp1), sp
	push	af
	push	bc
	push	de
	push	hl
	ld	hl, #0
	add	hl, sp
	ld	de, #_gr
	ld	b, #8
00002$:
	ld	a, (hl+)
	ld	(de), a
	inc	de
	dec	b
	jr	nz, 00002$
	add	sp, #8
	ret
00003$:
	jp	0x313e
__endasm;
}
/* L H E D C B F A: ENOSYS DE=FFDA, A=FF, carry, BC kept, SP balanced
   (HL is not part of the contract). */
static int enosys(unsigned char id){
 gprobe(id);
 if(gsp1!=gsp0)return 1;
 if(gr[2]!=0xda||gr[3]!=0xff)return 3;
 if(gr[4]!=0x57||gr[5]!=0x13)return 4;
 if(!(gr[6]&0x10)||gr[7]!=0xff)return 5;
 return 0;}
#define SVBK (*(volatile unsigned char *)0xff70)
'''

ABI = COMMON + GPROBE

SRC.update({
    # Blocked in sig_wait at depth (150-byte frame), woken by SIGTERM.
    'abiwdeep': (False, ABI + r'''
static int deep(void){volatile char b[150];int i,r;unsigned char k=SVBK;
 for(i=0;i<150;i+=10)b[i]=(char)(i^0x5a);
 r=sig_wait(200);
 for(i=0;i<150;i+=10)if(b[i]!=(char)(i^0x5a))return -9;
 if(SVBK!=k)return -8;
 return r;}
int main(void){int r;if(sig_catch(SIGF_TERM))return 1;r=deep();return 40+r;}
'''),
    # Times out (no signal): 30. Nothing caught / bad ticks: 31.
    'abiwtime': (False, ABI + 'int main(void){int r;if(sig_catch(SIGF_INT))return 1;r=sig_wait(3);return 30+r;}\n'),
    'abiwnone': (False, ABI + r'''
int main(void){if(sig_wait(5)!=-1||sig_wait(0)!=-1||sig_wait(256)!=-1)return 9;
 if(sig_catch(SIGF_TERM))return 8;if(sig_wait(0)!=-1||sig_wait(-1)!=-1)return 7;return 31;}
'''),
    # CPU-bound gate caller, never yields: preempted only by the timer.
    'abiwspin': (False, ABI + PROBE + r'''
static const int want[5]={6,106,107,109,235};
int main(void){unsigned int n;unsigned char k=SVBK,f=0;int r;
 for(n=0;n<600;++n){
  r=sys_abi(f);if(r!=want[f])return 2;
  if(++f==5)f=0;
  r=enosys((unsigned char)(n&1?255:(n&2?106:200)));if(r)return 10+r;
  seed=(unsigned char)(n*29+3);probe();r=check(seed);if(r)return 20+r;
  if(SVBK!=k)return 3;}
 return 7;}
'''),
    # Foreground: waits for Start+Select (caught SIGINT): 41.
    'abiwfg': (False, ABI + r'''
int main(void){int r;if(sig_catch(SIGF_INT))return 1;
 for(;;){r=sig_wait(255);if(r==SIGF_INT)return 41;if(r)return 2;}}
'''),
    'abilead': (True, ABI + r'''
static int w,g,r,a,s,f,i,d;
static const unsigned char bad[10]={0,50,105,106,109,200,234,235,254,255};
static int until_waiting(void){
 while(proc_info(w,PROC_SIGNALS)!=(PROC_SIGNALS_WAITING|(SIGF_TERM<<4))||proc_info(w,PROC_STATE)!=6){
  if(proc_info(w,PROC_STATE)<=0)return 1;yield();}
 return 0;}
int main(void){
 if(sys_abi(SYS_ABI_VERSION)!=6||sys_abi(SYS_ABI_DIRECT)!=106||sys_abi(SYS_ABI_FIRST_EXT)!=107)return 1;
 if(sys_abi(SYS_ABI_LIMIT)!=109||sys_abi(SYS_ABI_CAPACITY)!=235||sys_abi(5)!=-1||sys_abi(-1)!=-1)return 2;
 if(GB_SYS_SIG_WAIT!=108||GB_SYS_PROC_SIGNAL!=105||GB_SYSCALL_ABI!=6)return 3;
 for(i=0;i<10;++i){r=enosys(bad[i]);if(r)return 10+r;}
 if(sig_wait(5)!=-1)return 4;
 w=spawn("/usr/bin/abiwdeep");if(w<2)return 5;g=proc_info(w,PROC_GENERATION);
 if(until_waiting())return 6;
 /* An M3 suspend/resume keeps the wait: still asleep, still wakes on a signal. */
 if(proc_suspend(w,g)||proc_info(w,PROC_STATE)!=7)return 7;
 if(proc_resume(w,g))return 8;
 for(i=0;i<8;++i)yield();
 if(until_waiting())return 9;
 if(proc_signal(w,g,SIGTERM))return 10;
 if(waitpid(w)!=42)return 11;
 w=spawn("/usr/bin/abiwtime");if(w<2||waitpid(w)!=30)return 12;
 w=spawn("/usr/bin/abiwnone");if(w<2||waitpid(w)!=31)return 13;
 s=spawn("/usr/bin/spin");a=spawn("/usr/bin/abiwspin");if(s<2||a<2)return 14;
 while(proc_info(a,PROC_STATE)>0)yield();
 d=proc_info(a,PROC_DISPATCHES);
 if(waitpid(a)!=7)return 15;
 if(d<3)return 16;
 if(proc_kill_gen(s,proc_info(s,PROC_GENERATION))||waitpid(s)!=143)return 17;
 f=spawn_fg("/usr/bin/abiwfg","");if(f<2||waitpid(f)!=41)return 18;
 gb_puts("abileadok");return 0;}
'''),
})

NAMES = {'abilead', 'abiwdeep', 'abiwtime', 'abiwnone', 'abiwspin', 'abiwfg', 'spin'}
