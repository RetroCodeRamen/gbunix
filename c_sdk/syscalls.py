#!/usr/bin/env python3
"""GB/UNIX logical system-call registry: the single source of syscall IDs.

System-call ABI 6 (V11 ABI expansion). Every service has one stable logical
ID 0..254. The ID, not an address, is the portable contract: an SDK for
another architecture (the planned native x86 target) binds the same IDs and
names to its own entry mechanism; it does not run SM83 GBX code.

On SM83 (GBC) an ID is bound in one of two tiers:

* Direct tier, IDs 0..105: ``CALL $3000 + 3*ID``, a three-byte JP slot in
  fixed ROM bank 0. Unchanged since ABI 5 (same addresses, same register
  or SDCC stack conventions). Hot paths and raw register calls live here.
* Extended tier, IDs 107..234: the numbered gate at ``$3000 + 3*106``
  ($313E), the address the next direct slot would have had. Callers load
  the ID into A and JP (not CALL) to the gate, so the handler sees exactly
  the stack a direct call gives it (SDCC stack ABI, arguments at SP+2).
  The SDK emits one 5-byte stub per used service (c_sdk/sdcc/lib/sysx_*.c).

ID 106 is the gate itself and never a service. IDs 235..254 are reserved
(the gate doubles the 0-based extended index in 8 bits, so at most 128
extended IDs; a later revision may open them). ID 255 is permanently
invalid. Every ID the gate does not dispatch returns GB_ENOSYS (-38) in DE,
A=FF and carry set, with the stack and BC unchanged.

Generated files (``python -m c_sdk.syscalls --write``, checked by
tools/verify_reference and tests/test_abi_gate):
c_sdk/sdcc/gbsys.h and c_sdk/sdcc/lib/sysx_<name>.c.
"""
from pathlib import Path

SYSCALL_ABI = 6          # GBX5 header byte 14 of images built for this ABI
LEGACY_ABI = 0           # header byte 14 of ABI-5 images (direct tier only)
DIRECT_BASE = 0x3000
GATE_ID = 106
GATE = DIRECT_BASE + 3 * GATE_ID     # $313E
FIRST_EXT = 107
EXT_CAPACITY = 128                   # IDs 107..234
RESERVED = range(FIRST_EXT + EXT_CAPACITY, 255)   # 235..254
INVALID_ID = 255
ENOSYS = -38

# (id, kernel label, logical name, class). class 'raw': register ABI,
# assembly only, direct tier only. class 'sdcc': SDCC --sdcccall 0 stack ABI.
# The logical name of an sdcc entry is its SDK function/macro name.
DIRECT = [
    (0, 'sys_open', 'raw_open', 'raw'),
    (1, 'sys_read', 'raw_read', 'raw'),
    (2, 'sys_write', 'raw_write', 'raw'),
    (3, 'sys_close', 'raw_close', 'raw'),
    (4, 'sys_end', 'raw_end', 'raw'),
    (5, 'sys_truncate', 'raw_truncate', 'raw'),
    (6, 'resolve', 'raw_resolve', 'raw'),
    (7, 'api_putc', 'raw_putc', 'raw'),
    (8, 'api_puts', 'raw_puts', 'raw'),
    (9, 'sys_create', 'raw_create', 'raw'),
    (10, 'sys_mkdir', 'raw_mkdir', 'raw'),
    (11, 'sys_chdir', 'raw_chdir', 'raw'),
    (12, 'viewrender', 'raw_viewrender', 'raw'),
    (13, 'render', 'raw_render', 'raw'),
    (14, 'ir_sample', 'raw_ir_sample', 'raw'),
    (15, 'ir_led', 'raw_ir_led', 'raw'),
    (16, 'sys_seek', 'raw_seek', 'raw'),
    (17, 'sys_alloc', 'raw_alloc', 'raw'),
    (18, 'sys_bank_alloc', 'raw_bank_alloc', 'raw'),
    (19, 'sys_bank_free', 'raw_bank_free', 'raw'),
    (20, 'sys_bank_read', 'raw_bank_read', 'raw'),
    (21, 'sys_bank_write', 'raw_bank_write', 'raw'),
    (22, 'stdin_char', 'raw_stdin_char', 'raw'),
    (23, 'sys_farcall', 'raw_farcall', 'raw'),
    (24, 'term_clear', 'raw_term_clear', 'raw'),
    (25, 'term_cell', 'raw_term_cell', 'raw'),
    (26, 'term_refresh', 'raw_term_refresh', 'raw'),
    (27, 'term_key', 'raw_term_key', 'raw'),
    (28, 'term_clear', 'gb_clear', 'sdcc'),
    (29, 'term_sdcc_cell', 'gb_cell', 'sdcc'),
    (30, 'term_refresh', 'gb_refresh', 'sdcc'),
    (31, 'term_sdcc_key', 'gb_key', 'sdcc'),
    (32, 'sd_open', 'gb_raw_open', 'sdcc'),
    (33, 'sd_create', 'gb_raw_create', 'sdcc'),
    (34, 'sd_close', 'gb_raw_close', 'sdcc'),
    (35, 'sd_read', 'gb_raw_read', 'sdcc'),
    (36, 'sd_write', 'gb_raw_write', 'sdcc'),
    (37, 'sd_seek', 'gb_raw_seek', 'sdcc'),
    (38, 'sd_end', 'gb_raw_end', 'sdcc'),
    (39, 'sd_truncate', 'gb_raw_truncate', 'sdcc'),
    (40, 'sd_resolve', 'gb_raw_resolve', 'sdcc'),
    (41, 'proc_yield', 'raw_yield', 'raw'),
    (42, 'proc_pid', 'raw_pid', 'raw'),
    (43, 'proc_send', 'raw_send', 'raw'),
    (44, 'proc_recv', 'raw_recv', 'raw'),
    (45, 'proc_status', 'raw_status', 'raw'),
    (46, 'proc_exit', 'raw_exit', 'raw'),
    (47, 'sd_yield', 'yield', 'sdcc'),
    (48, 'sd_pid', 'getpid', 'sdcc'),
    (49, 'sd_send', 'send', 'sdcc'),
    (50, 'sd_recv', 'recv', 'sdcc'),
    (51, 'sd_status', 'peer_status', 'sdcc'),
    (52, 'sd_info', 'proc_info', 'sdcc'),
    (53, 'sd_kill', 'proc_kill', 'sdcc'),
    (54, 'sd_storage', 'storage_used', 'sdcc'),
    (55, 'sd_poll', 'poll_key', 'sdcc'),
    (56, 'sd_spawn', 'spawn', 'sdcc'),
    (57, 'sd_rowcolor', 'gb_rowcolor', 'sdcc'),
    (58, 'sd_recv_wait', 'recv_wait', 'sdcc'),
    (59, 'sd_waitpid', 'waitpid', 'sdcc'),
    (60, 'sd_sleep', 'sleep_ticks', 'sdcc'),
    (61, 'sd_cellcolor', 'gb_cellcolor', 'sdcc'),
    (62, 'sd_namechar', 'proc_namechar', 'sdcc'),
    (63, 'sd_canwrite', 'gb_raw_canwrite', 'sdcc'),
    (64, 'sd_rom_read', 'gb_rom_read', 'sdcc'),
    (65, 'sd_publish', 'gb_publish', 'sdcc'),
    (66, 'sd_meminfo', 'mem_info', 'sdcc'),
    (67, 'sd_bankalloc', 'bank_alloc', 'sdcc'),
    (68, 'sd_bankfree', 'bank_free', 'sdcc'),
    (69, 'sd_bankread', 'bank_read', 'sdcc'),
    (70, 'sd_bankwrite', 'bank_write', 'sdcc'),
    (71, 'sd_capacity', 'storage_capacity', 'sdcc'),
    (72, 'sd_spawn_fg', 'spawn_fg', 'sdcc'),
    (73, 'sd_chdir', 'chdir', 'sdcc'),
    (74, 'sd_mkdir', 'mkdir', 'sdcc'),
    (75, 'sd_console_pwd', 'gb_console_pwd', 'sdcc'),
    (76, 'sd_console_list', 'gb_console_list', 'sdcc'),
    (77, 'sd_console_reset', 'gb_console_reset', 'sdcc'),
    (78, 'sd_console_readline', 'gb_console_readline', 'sdcc'),
    (79, 'sd_init_info', 'gb_init_info', 'sdcc'),
    (80, 'sd_init_ready', 'gb_init_ready', 'sdcc'),
    (81, 'sd_console_session', 'gb_console_session', 'sdcc'),
    (82, 'sd_kill_gen', 'proc_kill_gen', 'sdcc'),
    (83, 'sd_replace', 'gb_replace_if', 'sdcc'),
    (84, 'sd_init_switch', 'gb_init_switch', 'sdcc'),
    (85, 'sd_spawn_writer', 'spawn_writer', 'sdcc'),
    (86, 'sd_bind', 'stream_bind', 'sdcc'),
    (87, 'sd_dirnext', 'dir_next', 'sdcc'),
    (88, 'sd_output_fd', 'stream_output_fd', 'sdcc'),
    (89, 'sd_tiles', 'gb_tiles', 'sdcc'),
    (90, 'sd_tile_row', 'gb_tile_row', 'sdcc'),
    (91, 'sd_gfx_show', 'gb_gfx_show', 'sdcc'),
    (92, 'sd_pointer', 'gb_pointer', 'sdcc'),
    (93, 'sd_factory_reset', 'gb_factory_reset', 'sdcc'),
    (94, 'sd_unlink', 'gb_unlink', 'sdcc'),
    (95, 'sd_restore', 'gb_restore', 'sdcc'),
    (96, 'sd_openwrite', 'gb_raw_openwrite', 'sdcc'),
    (97, 'sd_rename', 'gb_rename', 'sdcc'),
    (98, 'sd_rmdir', 'gb_rmdir', 'sdcc'),
    (99, 'sd_input_read', 'gb_input_read', 'sdcc'),
    (100, 'sd_keyboard_show', 'gb_keyboard_show', 'sdcc'),
    (101, 'sd_startup', 'gb_startup_arg', 'sdcc'),
    (102, 'sd_proc_next', 'proc_next', 'sdcc'),
    (103, 'sd_spawn_stage', 'spawn_stage', 'sdcc'),
    (104, 'sd_swap', 'proc_swap', 'sdcc'),
    (105, 'sd_signal', 'proc_signal', 'sdcc'),
]

# Extended tier. (id, logical name, handler kind, kernel label, C prototype).
# kind 'resident': fixed/bank-1 handler reached by JP with the caller's
#   stack unchanged (arguments at SP+2); it may block, yield and resume.
# kind 'service': bank-15 leaf (kernel/services.py rules: never yields);
#   the gate maps bank 15 and CALLs it, so its arguments are at SP+4.
EXTENDED = [
    (107, 'sys_abi', 'service', 'service_sys_abi', 'int sys_abi(int field)'),
    (108, 'sig_wait', 'resident', 'sd_sig_wait', 'int sig_wait(int ticks)'),
]

# sys_abi(field) values, in field order.
ABI_FIELDS = ('SYS_ABI_VERSION', 'SYS_ABI_DIRECT', 'SYS_ABI_FIRST_EXT', 'SYS_ABI_LIMIT', 'SYS_ABI_CAPACITY')


def ext_limit():
    """One past the highest assigned extended ID."""
    return FIRST_EXT + len(EXTENDED)


def abi_values():
    return (SYSCALL_ABI, GATE_ID, FIRST_EXT, ext_limit(), FIRST_EXT + EXT_CAPACITY)


def address(i):
    """Direct-tier entry address of ID i."""
    assert 0 <= i < GATE_ID
    return DIRECT_BASE + 3 * i


def validate():
    assert [r[0] for r in DIRECT] == list(range(GATE_ID))
    assert all(c in ('raw', 'sdcc') for *_, c in DIRECT)
    assert [e[0] for e in EXTENDED] == list(range(FIRST_EXT, ext_limit()))
    assert len(EXTENDED) <= EXT_CAPACITY and all(k in ('resident', 'service') for _, _, k, _, _ in EXTENDED)
    names = [r[2] for r in DIRECT] + [e[1] for e in EXTENDED]
    assert len(names) == len(set(names))
    assert GATE == 0x313E and FIRST_EXT == GATE_ID + 1 and RESERVED == range(235, 255)


validate()
ROOT = Path(__file__).resolve().parent


def header():
    out = ['/* Generated by c_sdk/syscalls.py; do not edit. GB/UNIX system-call ABI %d. */' % SYSCALL_ABI,
           '#ifndef GBUNIX_GBSYS_H', '#define GBUNIX_GBSYS_H',
           '/* Stable logical syscall IDs (portable contract). IDs 0..105 are the',
           '   SM83 direct tier ($3000 + 3*ID); 107.. use the numbered gate. */',
           '#define GB_SYSCALL_ABI %d' % SYSCALL_ABI,
           '#define GB_SYS_GATE_ID %d       /* the gate itself, never a service */' % GATE_ID,
           '#define GB_SYS_FIRST_EXT %d' % FIRST_EXT,
           '#define GB_SYS_EXT_CAPACITY %d  /* extended IDs %d..%d */' % (EXT_CAPACITY, FIRST_EXT, FIRST_EXT + EXT_CAPACITY - 1),
           '#define GB_SYS_INVALID %d       /* never assigned */' % INVALID_ID,
           '#define GB_ENOSYS (%d)          /* ID not dispatched by this kernel */' % ENOSYS]
    for i, _, name, cls in DIRECT:
        out.append('#define GB_SYS_%s %d%s' % (name.upper(), i, '  /* raw register ABI */' if cls == 'raw' else ''))
    for i, name, *_ in EXTENDED:
        out.append('#define GB_SYS_%s %d' % (name.upper(), i))
    out.append('/* Extended-tier services (ordinary functions; the SDK library stub')
    out.append('   loads the ID and jumps to the gate). */')
    for _, _, _, _, proto in EXTENDED:
        out.append(proto + ';')
    out.append('/* sys_abi(field): -1 for an unknown field. */')
    for k, (name, v) in enumerate(zip(ABI_FIELDS, abi_values())):
        out.append('#define %s %d' % (name, k))
    out.append('#endif')
    return '\n'.join(out) + '\n'


def stub(entry):
    i, name, _, _, proto = entry
    arg = proto[proto.index('(') + 1:-1].split()[-1]
    return ('/* Generated by c_sdk/syscalls.py; do not edit. Extended syscall ID %d\n'
            '   through the ABI %d gate at %04X: JP keeps the caller\'s stack frame. */\n'
            '#include "gbsys.h"\n'
            '%s __naked\n{\n\t%s;\n\t__asm\n\tld\ta, #%d\n\tjp\t0x%04x\n\t__endasm;\n}\n'
            % (i, SYSCALL_ABI, GATE, proto, arg, i, GATE))


def generated():
    files = {ROOT / 'sdcc' / 'gbsys.h': header()}
    for e in EXTENDED:
        files[ROOT / 'sdcc' / 'lib' / ('sysx_%s.c' % e[1])] = stub(e)
    return files


def stale():
    """Generated files that differ from the registry, plus orphan stubs."""
    files = generated()
    bad = [str(p) for p, text in files.items() if not p.exists() or p.read_text() != text]
    bad += [str(p) for p in (ROOT / 'sdcc' / 'lib').glob('sysx_*.c') if p not in files]
    return bad


if __name__ == '__main__':
    import sys
    if '--write' in sys.argv:
        for p, text in generated().items():
            p.write_text(text)
        for p in (ROOT / 'sdcc' / 'lib').glob('sysx_*.c'):
            if p not in generated():
                p.unlink()
    left = stale()
    print('stale:', left) if left else print('OK: %d direct, %d extended IDs, ABI %d' % (len(DIRECT), len(EXTENDED), SYSCALL_ABI))
    sys.exit(1 if left else 0)
