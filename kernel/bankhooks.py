"""Banked data memory and an opt-in terminal syscall hook."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, NATIVE_ACTIVE, TERMINAL_PID
from kernel.proctable import FLAGS, F_DYN
def build_bankhooks(g):
 globals().update(g)
 ACTIVE=NATIVE_ACTIVE; MASK=0xcb70; BANK=0xcb71; CNT=0xcb72; OFFSET=0xcb73; BUF=0xcb75; DIR=0xcb77; CH=0xcb78; MARK=0xcb79; BOOTOLD=0xcb7a; HOOKLEN=0xcb7b; HOOKBANK=0xcb7c; CODEMASK=0xcb6c; BOUNCE=0xc800
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 def resetbank():call('resource_restore')
 label('bank_reset'); get(CODEMASK); put(MASK); ret()
 label('boot_begin'); get(0xa005); put(BOOTOLD); ld(0xa5); put(0xa005); ret()
 label('boot_guard'); get(BOOTOLD); cp(0xa5); jnz('boot_guard_done'); ld(1); put(SAFE); label('boot_guard_done'); call('bank_reset'); ret()
 label('boot_success'); zero(); put(0xa005); ret()

 label('bank_require'); get(GROUP_ACTIVE); emit(0xb7); jnz('workspace_require'); ldhget(0x70); emit(0xe6,7); cp(1); jnz('syserr'); get(ACTIVE); emit(0xb7); jz('syserr'); emit(0x78); cp(2); jc('syserr'); cp(7); jnc('syserr'); call('bank_bit'); emit(0x47); get(CODEMASK); emit(0xa0); jnz('syserr'); get(MASK); emit(0xa0); jz('syserr'); zero(); ret()
 label('sys_bank_alloc'); get(GROUP_ACTIVE); emit(0xb7); jnz('workspace_alloc'); ldhget(0x70); emit(0xe6,7); cp(1); jnz('syserr'); get(ACTIVE); emit(0xb7); jz('syserr'); ld(2); put(BANK)
 label('bank_find'); get(BANK); emit(0x47); call('bank_bit'); emit(0x47); get(MASK); emit(0xa0); jz('bank_found'); get(BANK); emit(0x3c); put(BANK); cp(7); jc('bank_find'); jp('syserr')
 label('bank_found'); get(MASK); emit(0xb0); put(MASK); get(BANK); ldhput(0x70); label('bank_clear'); call('clear_mapped_bank'); resetbank(); get(BANK); emit(0xb7); ret()
 # 16 stores per iteration, 256 iterations; clears all 4096 bytes.
 label('clear_mapped_bank');hl(0xd000);zero();emit(0x06,0)
 label('clear_mapped_loop');emit(*([0x22]*16),0x05);jnz('clear_mapped_loop');ret()
 label('sys_bank_free'); emit(0x78); put(BANK); call('bank_require'); jc('syserr'); get(GROUP_ACTIVE); emit(0xb7); jnz('workspace_free'); get(BANK); emit(0x47); call('bank_bit'); emit(0x2f,0x47); get(MASK); emit(0xa0); put(MASK); zero(); ret()

 # B bank, HL offset, DE pointer in app arena, C count.
 label('sys_bank_read'); zero(); jp('bank_copy_setup'); label('sys_bank_write'); ld(1)
 label('bank_copy_setup'); put(DIR); store16(OFFSET); emit(0x7b); put(BUF); emit(0x7a); put(BUF+1); emit(0x78); put(BANK); emit(0x79); put(CNT); call('bank_require'); jc('syserr')
 load16(OFFSET); emit(0x7c); cp(16); jnc('syserr'); get(CNT); emit(0x5f,0x16,0,0x19,0x7c); cp(16); jc('bank_offset_ok'); jnz('syserr'); emit(0x7d,0xb7); jnz('syserr'); label('bank_offset_ok')
 load16(BUF); emit(0x7c); cp(0xd0); jc('syserr'); cp(0xe0); jnc('syserr'); get(CNT); emit(0x5f,0x16,0,0x19,0x7c); cp(0xe0); jc('bank_buf_ok'); jnz('syserr'); emit(0x7d,0xb7); jnz('syserr'); label('bank_buf_ok'); get(CNT); emit(0xb7); jz('bank_copy_done'); get(DIR); emit(0xb7); jz('bank_read')
 load16(BUF); de(BOUNCE); call('bank_memcpy'); get(BANK); ldhput(0x70); load16(OFFSET); de(0xd000); emit(0x19,0x54,0x5d); hl(BOUNCE); call('bank_memcpy'); jp('bank_copy_done')
 label('bank_read'); get(BANK); ldhput(0x70); load16(OFFSET); de(0xd000); emit(0x19); de(BOUNCE); call('bank_memcpy'); resetbank(); load16(BUF); emit(0x54,0x5d); hl(BOUNCE); call('bank_memcpy')
 label('bank_copy_done'); resetbank(); get(CNT); emit(0xb7); ret()
 label('bank_memcpy'); get(CNT); emit(0x47); label('bank_memcpy_loop'); emit(0x2a,0x12,0x13,0x05); jnz('bank_memcpy_loop'); ret()
 # Public terminal calls only; kernel/recovery output is immutable.
 label('api_puts'); emit(0x2a,0xb7); jz('api_puts_end'); emit(0xe5); call('api_putc'); emit(0xe1); jp('api_puts'); label('api_puts_end'); ret()
 label('api_putc'); put(CH);get(GROUP_ACTIVE);emit(0xb7);jz('hook_check');jp('stream_put');label('hook_group');get(TERMINAL_PID);cp(1);jnz('hook_owner');get(BACKGROUND_ACTIVE);emit(0xb7);jnz('hook_root');get(CURRENT_PID);cp(2);jnz('hook_root');get(FLAGS+1);emit(0xe6,F_DYN);jz('hook_check');label('hook_root');ld(1);label('hook_owner');emit(0x47);get(CURRENT_PID);emit(0xb8);jnz('hook_silent');label('hook_check'); get(SAFE); emit(0xb7); jnz('hook_plain'); get(JFAULT); emit(0xb7); jnz('hook_plain'); ld(HOOKID); call('patchaddr'); emit(0x7e,0xb7); jz('hook_plain'); ld(HOOKID); call('data'); get(DLENHI); emit(0xb7); jnz('hook_plain'); get(DLEN); cp(5); jc('hook_plain'); emit(0xd6,4); put(HOOKLEN)
 for v in b'GBH\x01':emit(0x2a); cp(v); jnz('hook_plain')
 ldhget(0x70); emit(0xe6,7); put(HOOKBANK); ld(7); ldhput(0x70); de(0xd000); get(HOOKLEN); emit(0x47); label('hook_copy'); emit(0x2a,0x12,0x13,0x05); jnz('hook_copy'); get(0xa004); put(MARK); ld(0xa5); put(0xa004); get(CH); call(0xd000); put(CH); get(HOOKBANK); ldhput(0x70); get(MARK); put(0xa004)
 label('hook_plain'); get(CH); jp('putc');label('hook_silent');get(CH);ret()
 label('do_filter'); call('getarg'); jp('api_puts')
 label('do_pages'); call('vinit'); call('vbank_report'); call('puts'); printstr('pages_legend'); ret(); string('pages_legend','K kernel S shell\nC code T task\nD data X context\nH hook R reserved\n. free')

def build_bank_bit(g):
 globals().update(g)
 label('bank_bit'); hl('bank_bits'); emit(0x78,0xd6,2,0x5f,0x16,0,0x19,0x7e); ret(); label('bank_bits'); emit(1,2,4,8,16)
