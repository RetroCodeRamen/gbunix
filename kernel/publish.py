"""Journaled publication of a completed ordinary file over an existing one."""
from kernel.state import GROUP_ACTIVE
def build_publish(g):
 globals().update(g)
 J=0xbe00 # source ID, target ID, old head, new head, checksum, marker
 label('sd_publish');get(JFAULT);emit(0xb7);jnz('sd_fail');get(GROUP_ACTIVE);emit(0xb7);jnz('sd_fail')
 hl(FDS);emit(0x06,4);de(4);label('pub_fdcheck');emit(0x7e,0xb7);jnz('sd_fail');emit(0x19,0x05);jnz('pub_fdcheck')
 # Closed descriptors retain stale bytes, so only check active flags (see below).
 label('pub_args');hl(2);emit(0x39,0x2a,0x5f,0x2a,0x57,0x2a,0x66,0x6f,0xe5,0x62,0x6b)
 call('resolve');jc('pub_bad_stack');cp(N);jnc('pub_bad_stack');put(J);call('type');cp(1);jnz('pub_bad_stack')
 emit(0xe1);call('resolve');jc('sd_fail');cp(N);jnc('sd_fail');put(J+1);emit(0x47);get(J);emit(0xb8);jz('sd_fail');get(J+1);call('type');cp(1);jnz('sd_fail')
 get(J);call('pub_validate');jc('sd_fail');get(J+1);call('pub_validate');jc('sd_fail')
 get(J);call('record');de(12);emit(0x19,0x7e);put(J+3);get(J+1);call('record');de(12);emit(0x19,0x7e);put(J+2);emit(0xb7);jz('pub_prepare');emit(0x47);get(J+3);emit(0xb8);jz('sd_fail')
 label('pub_prepare');call('pub_checksum');put(J+4);ld(0xa5);put(J+5);call('publish_replay');get(JFAULT);emit(0xb7);jnz('sd_fail');zero();jp('sd_result')
 label('pub_bad_stack');emit(0xe1);jp('sd_fail')
 # Validate entire chain / inline checksum via temporary descriptor zero.
 label('pub_validate');call('openindex');jc('syserr');emit(0x06,0);call('chain_setup');jc('pub_val_bad');call('chain_size');jc('pub_val_bad');emit(0x06,0);jp('sys_close')
 label('pub_val_bad');emit(0x06,0);call('sys_close');jp('syserr')
 label('pub_checksum');hl(J);emit(0x06,4);zero();label('pub_sum');emit(0x86,0x23,0x05);jnz('pub_sum');ret()
 label('publish_replay');get(J+5);emit(0xb7);jz('pub_done');cp(0xa5);jnz('pub_fault');call('pub_checksum');emit(0x47);get(J+4);emit(0xb8);jnz('pub_fault')
 get(J);cp(N);jnc('pub_fault');emit(0x47);get(J+1);cp(N);jnc('pub_fault');emit(0xb8);jz('pub_fault')
 get(J);call('type');cp(1);jnz('pub_fault');get(J+1);call('type');cp(1);jnz('pub_fault')
 get(J+2);call("capcheck");jnc('pub_fault');get(J+3);call("capcheck");jnc('pub_fault');emit(0x47);get(J);call('record');de(12);emit(0x19,0x7e,0xb8);jnz('pub_fault')
 get(J+2);emit(0xb7);jz('pub_copy');emit(0xb8);jz('pub_fault')
 # Source record remains intact even after clearing its first name byte.
 label('pub_copy');get(J+1);call('record');de(12);emit(0x19,0xe5);get(J);call('record');de(12);emit(0x19,0xd1,0x06,50)
 label('pub_copy_loop');emit(0x2a,0x12,0x13,0x05);jnz('pub_copy_loop')
 get(J);call('record');zero();emit(0x77);get(J+2);call('chain_free');zero();put(J+5)
 label('pub_done');ret()
 label('pub_fault');ld(1);put(JFAULT);put(SAFE);ret()
