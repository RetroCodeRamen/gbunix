"""Journaled publication of a completed ordinary file over an existing one."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, TERMINAL_PID, BACKGROUND_ACTIVE
from kernel import proctable as T
from kernel.streams import WR as STREAM_WR, RD as STREAM_RD, IN as STREAM_IN, OUT as STREAM_OUT
from kernel.replace import OLD_HEAD
def build_publish(g):
 globals().update(g)
 J=0xbe00 # source ID, target ID, old head, new head, checksum, marker
 label('sd_publish');call('mutation_guard');jc('sd_fail');jp('pub_args')
 label('mutation_guard');get(JFAULT);emit(0xb7);jnz('mutation_busy');get(J+5);emit(0xb7);jnz('mutation_busy');get(BACKGROUND_ACTIVE);emit(0xb7);jnz('mutation_busy')
 hl(FDS);emit(0x06,4);de(4);label('pub_fdcheck');emit(0x7e,0xb7);jnz('mutation_busy');emit(0x19,0x05);jnz('pub_fdcheck')
 # Other cooperative tasks cannot run during publication. Refuse live
 # descriptor aliases and all pipe/redirect routes; a foreground installer
 # may run as a normal G-Shell child. Exclude the active slot's stale snapshot.
 get(GROUP_ACTIVE);emit(0xb7);jz('mutation_ready')
 get(CURRENT_PID);emit(0x47);get(TERMINAL_PID);emit(0xb8);jnz('mutation_busy')
 # Avoid collision with the builder's unrelated console OUT (C005).
 for addr in (STREAM_WR,STREAM_RD,STREAM_IN,STREAM_OUT):
  get(addr);emit(0xb7);jnz('mutation_busy')
 # Every other held descriptor's saved FD snapshot must be closed.
 emit(0xf3);ldhget(0x70);emit(0xf5);ld(6);ldhput(0x70);emit(0x0e,0)
 label('pub_desc_loop');emit(0x79);T.at(emit,T.FLAGS);emit(0x7e,0xe6,T.F_USED);jz('pub_desc_next')
 get(CURRENT_PID);emit(0x3d,0xb9);jz('pub_desc_next')
 emit(0x79,0xcb,0x37,0xc6,T.SAVED_FDS&255,0x6f,0x26,T.SAVED_FDS>>8,0x06,4);de(4)
 label('pub_saved');emit(0x7e,0xb7);jnz('pub_group_busy');emit(0x19,0x05);jnz('pub_saved')
 label('pub_desc_next');emit(0x0c,0x79);cp(T.NDESC);jc('pub_desc_loop')
 emit(0xf1);ldhput(0x70);emit(0xfb);jp('mutation_ready')
 label('pub_group_busy');emit(0xf1);ldhput(0x70);emit(0xfb);jp('mutation_busy')
 # Closed descriptors retain stale bytes, so only check active flags (see below).
 label('mutation_busy');emit(0x37);ret();label('mutation_ready');zero();ret()
 label('pub_args');hl(2);emit(0x39,0x2a,0x5f,0x2a,0x57,0x2a,0x66,0x6f,0xe5,0x62,0x6b)
 call('resolve');jc('pub_bad_stack');cp(N);jnc('pub_bad_stack');put(J);call('type');cp(1);jnz('pub_bad_stack')
 emit(0xe1);call('resolve');jc('pub_hidden_target');cp(N);jnc('pub_first_shadow');put(J+1);emit(0x47);get(J);emit(0xb8);jz('sd_fail');get(J+1);call('type');cp(1);jnz('sd_fail')
 get(J);call('pub_validate');jc('sd_fail');get(OLD_HEAD);put(J+3)
 get(J+1);call('pub_validate');jc('sd_fail')
 get(OLD_HEAD);put(J+2);emit(0xb7);jz('pub_prepare');emit(0x47);get(J+3);emit(0xb8);jz('sd_fail')
 label('pub_prepare');call('pub_checksum');put(J+4);ld(0xa5);put(J+5);call('publish_replay');get(JFAULT);emit(0xb7);jnz('sd_fail');zero();jp('sd_result')
 # A7: publish the completed source record at the immutable target's
 # ordinary path. No allocation or payload copy; rename and parent are redo.
 label('pub_hidden_target');get(TMP);cp(1);jnz('sd_fail');call('writable_parent');jc('sd_fail');call('lookup_base');cp(ROOT);jz('sd_fail');
 label('pub_first_shadow');cp(VSTART);jc('pub_shadow_type');cp(FSTART);jc('sd_fail')
 label('pub_shadow_type');call('type');cp(1);jnz('sd_fail')
 call('writable_parent');jc('sd_fail');get(PARENT);put(J+1)
 get(J);call('pub_validate');jc('sd_fail')
 hl(J+6);emit(0x06,12);label('pub_name_zero');zero();emit(0x22,0x05);jnz('pub_name_zero')
 hl(NAME);de(J+6);call('copyz');call('pub_shadow_checksum');put(J+18)
 ld(0xa7);put(J+5);call('publish_replay');get(JFAULT);emit(0xb7);jnz('sd_fail');zero();jp('sd_result')
 label('pub_shadow_checksum');get(J);emit(0x47);get(J+1);emit(0x80);hl(J+6);emit(0x06,12);label('pub_shadow_sum');emit(0x86,0x23,0x05);jnz('pub_shadow_sum');ret()
 label('pub_shadow_replay');call('pub_shadow_checksum');emit(0x47);get(J+18);emit(0xb8);jnz('pub_fault')
 get(J);cp(N);jnc('pub_fault');call('type');cp(1);jnz('pub_fault')
 get(J+1);put(PARENT);cp(N);jc('pub_fault');call('writable_parent');jc('pub_fault')
 get(J+6);emit(0xb7);jz('pub_fault');get(J+17);emit(0xb7);jnz('pub_fault')
 hl(J+6);emit(0x06,11);label('pub_name_check');emit(0x2a,0xb7);jz('pub_name_valid');cp(33);jc('pub_fault');cp(47);jz('pub_fault');cp(127);jnc('pub_fault');emit(0x05);jnz('pub_name_check')
 label('pub_name_valid');get(J);call('pub_validate');jc('pub_fault')
 get(J);call('record');emit(0x54,0x5d);hl(J+6);emit(0x06,12);label('pub_name_copy');emit(0x2a,0x12,0x13,0x05);jnz('pub_name_copy')
 get(J);call('record');emit(0x19);get(J+1);emit(0x77);zero();put(J+5);ret()
 label('pub_bad_stack');emit(0xe1);jp('sd_fail')
 # Descriptor-independent validation works even after replay cleared the
 # temporary name. The data fields stay intact until the marker clears.
 label('pub_validate');put(DID);call('record');de(12);emit(0x19,0x7e);put(OLD_HEAD);jp('chain_size')
 label('pub_checksum');hl(J);emit(0x06,4);zero();label('pub_sum');emit(0x86,0x23,0x05);jnz('pub_sum');ret()
 label('publish_replay');get(JFAULT);emit(0xb7);jnz('pub_done');get(J+5);emit(0xb7);jz('pub_done');cp(0xa9);jz('journalreplay');cp(0xad);jz('journalreplay');cp(0xae);jz('journalreplay');cp(0xaa);jz('inline_replay');cp(0xab);jz('blockredo_replay');cp(0xac);jz('blockredo_new_replay');cp(0xa8);jz('overlay_replay');cp(0xa6);jz('replace_replay');cp(0xa7);jz('pub_shadow_replay');cp(0xa5);jnz('pub_fault');call('pub_checksum');emit(0x47);get(J+4);emit(0xb8);jnz('pub_fault')
 get(J);cp(N);jnc('pub_fault');emit(0x47);get(J+1);cp(N);jnc('pub_fault');emit(0xb8);jz('pub_fault')
 get(J);call('type');cp(1);jnz('pub_fault');get(J+1);call('type');cp(1);jnz('pub_fault')
 get(J+2);call("capcheck");jnc('pub_fault');get(J+3);call("capcheck");jnc('pub_fault');emit(0x47);get(J);call('record');de(12);emit(0x19,0x7e,0xb8);jnz('pub_fault')
 get(J+2);emit(0xb7);jz('pub_copy');emit(0xb8);jz('pub_fault')
 # Source record remains intact even after clearing its first name byte.
 label('pub_copy');get(J);call('pub_validate');jc('pub_fault')
 get(J+1);call('record');de(12);emit(0x19,0xe5);get(J);call('record');de(12);emit(0x19,0xd1,0x06,50)
 label('pub_copy_loop');emit(0x2a,0x12,0x13,0x05);jnz('pub_copy_loop')
 get(J);call('record');zero();emit(0x77);get(J+2);call('chain_free');zero();put(J+5)
 label('pub_done');ret()
 label('pub_fault');ld(1);put(JFAULT);put(SAFE);ret()
