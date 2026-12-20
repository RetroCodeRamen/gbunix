"""SDCC call(0) stack wrappers for the native filesystem ABI."""
def build_sdccfs(g):
 globals().update(g)
 # DE result, 0..255 or -1. All native registers volatile.
 for name,target in [('sd_open','sys_open'),('sd_create','sys_create'),('sd_resolve','resolve'),('sd_chdir','sys_chdir'),('sd_mkdir','sys_mkdir')]:
  label(name); hl(2); emit(0x39,0x2a,0x66,0x6f); call(target); jp('sd_result')
 def fd():
  hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('sd_fail')
 for name,target in [('sd_close','sys_close'),('sd_end','sys_end'),('sd_truncate','sys_truncate')]:
  label(name); fd(); call(target); jp('sd_result')
 for name,target in [('sd_read','sys_read'),('sd_write','sys_write')]:
  label(name); fd(); emit(0x2a,0x5f,0x2a,0x57,0x2a,0x4f,0x7e,0xb7); jnz('sd_fail'); emit(0x62,0x6b); call(target); jp('sd_result')
 label('sd_seek'); fd(); emit(0x2a,0x66,0x6f); call('sys_seek')
 jp('sd_result')

def build_sdcc_result(g):
 globals().update(g)
 from kernel.proctable import PREEMPT
 label('sd_result'); jc('sd_fail'); emit(0x5f,0x16,0); jp('sd_exit')
 label('sd_fail'); de(0xffff)
 # Common SDCC result exit (M2d). A dispatch that came due while this call ran
 # in the kernel is requested here: raise the timer IF bit and let the
 # hardware decide. If IME is on, the interrupt is taken exactly at
 # sd_kick_pc, where only POP AF and RET remain. clock_irq recognises that PC
 # and performs those two instructions itself, so the preemption predicate
 # then sees the caller's return address as the interrupted PC. A, F and DE
 # are returned unchanged on every path.
 label('sd_exit'); emit(0xf5); get(PREEMPT); emit(0xb7); jnz('sd_kick'); emit(0xf1); ret()
 label('sd_kick'); ldhget(0x0f); emit(0xf6,4); ldhput(0x0f)
 label('sd_kick_pc'); emit(0xf1); ret()
