"""Session-only ring and root command history in bank 7 above the legacy hook page."""
from kernel.state import CONSOLE_HEAD,CONSOLE_SESSION,HIST_NEXT,HIST_COUNT,HIST_NAV,HIST_BASE,HIST_DRAFT,CURRENT_PID,GROUP_ACTIVE
from kernel.proctable import HIST_BANK
def build_console_history(g):
 globals().update(g)
 label('console_evict'); get(CONSOLE_HEAD); emit(0x3c,0xe6,31); put(CONSOLE_HEAD); ld(31); put(ROW); call('rowaddr')
 emit(0xc5,0x06,20); label('evict_clear'); ld(32); emit(0x22,0x05); jnz('evict_clear'); emit(0xc1); ld(31); ret()
 label('sd_console_session'); call('terminal_owner'); jc('sd_fail'); get(GROUP_ACTIVE); emit(0xb7); jz('sd_fail'); get(CURRENT_PID); cp(1); jnz('sd_fail')
 hl(2); emit(0x39,0x2a,0x47,0x7e,0xb7); jnz('sd_fail'); emit(0x78); cp(2); jnc('sd_fail'); put(CONSOLE_SESSION); zero(); put(HIST_NEXT); put(HIST_COUNT); put(HIST_NAV); call('clearout'); de(0); ret()
 label('history_allowed'); get(CONSOLE_SESSION); emit(0xb7); jz('history_denied'); get(CURRENT_PID); cp(1); jnz('history_denied'); get(0xc953); emit(0xb7); jz('history_denied'); zero(); ret()
 label('history_denied'); emit(0x37); ret()
 label('history_begin'); call('history_allowed'); emit(0xd8); zero(); put(HIST_NAV); ret()
 label('history_addr'); hl(HIST_BASE); emit(0xb7); jz('history_addr_done'); de(38)
 label('history_addr_loop'); emit(0x19,0x3d); jnz('history_addr_loop')
 label('history_addr_done'); ret()
 label('history_save'); call('history_allowed'); emit(0xd8); get(LEN); emit(0xb7,0xc8); ld(HIST_BANK); ldhput(0x70); get(HIST_NEXT); call('history_addr'); emit(0x54,0x5d); hl(CMD); call('copyz'); ld(1); ldhput(0x70)
 get(HIST_NEXT); emit(0x3c,0xe6,31); put(HIST_NEXT); get(HIST_COUNT); cp(32); emit(0xd0,0x3c); put(HIST_COUNT); ret()
 label('history_older'); call('history_allowed'); emit(0xd8); get(HIST_NAV); emit(0x47); get(HIST_COUNT); emit(0xb8,0xc8); ld(HIST_BANK); ldhput(0x70); get(HIST_NAV); emit(0xb7); jnz('history_older_next'); hl(CMD); de(HIST_DRAFT); call('copyz')
 label('history_older_next'); get(HIST_NAV); emit(0x3c); put(HIST_NAV); jp('history_recall')
 label('history_newer'); call('history_allowed'); emit(0xd8); get(HIST_NAV); emit(0xb7,0xc8,0x3d); put(HIST_NAV); ld(HIST_BANK); ldhput(0x70)
 label('history_recall'); get(HIST_NAV); emit(0xb7); jz('history_draft'); emit(0x47); get(HIST_NEXT); emit(0x90,0xe6,31); call('history_addr'); jp('history_copy')
 label('history_draft'); hl(HIST_DRAFT)
 label('history_copy'); de(CMD); call('copyz'); ld(1); ldhput(0x70); hl(CMD); call('strlen'); put(LEN); ret()
