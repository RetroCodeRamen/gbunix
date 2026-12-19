"""Frame-sampled foreground input; physical sampling stays in fixed ROM.

The raw ISR recovery chord is deliberately independent. No IRQ queue, no
yield or ROM mapper changes while a frame event is being constructed.
"""
# Event layout shared with c_sdk/sdcc/input.h.
PAD=0; POINTER=1; TEXT=2
SOURCE_PAD=1
SIZE=10
ENTER=13; BACK=8; CANCEL=27
SCROLL_UP=128; SCROLL_DOWN=129; HISTORY_UP=130; HISTORY_DOWN=131

def build_input(g):
 globals().update(g)
 # Current sample in A, rising in B, falling in C. HL/DE preserved.
 # Snapshot held state on terminal ownership change, not a phantom press.
 label('input_reset');emit(0xc5);call('joy');put(PREV);put(KEYS);emit(0xc1);zero();ret()
 label('input_sample');call('joy');put(KEYS)
 get(PREV);emit(0x4f,0x2f,0xa0,0x47)
 get(KEYS);emit(0x2f,0xa1,0x4f)
 get(KEYS);put(PREV);emit(0xb7);ret()
 # Convert a fresh physical keyboard action to a logical key. Cursor/page
 # navigation changes the selection only and returns zero (no key event).
 label('input_key');emit(0x48,0x47,0xe6,0xa0);cp(0xa0);jz('input_cancel')
 for mask,key in ((36,SCROLL_UP),(40,SCROLL_DOWN),(68,HISTORY_UP),(72,HISTORY_DOWN)):
  emit(0x78);cp(mask);jz('input_key_'+str(key))
 for mask,handler in ((128,'input_enter'),(64,'input_mode'),(32,'input_back'),(16,'keyboard_char'),(1,'input_right'),(2,'input_left'),(4,'input_up'),(8,'input_down')):
  emit(0x79,0xe6,mask);jnz(handler)
 zero();ret()
 for name,key in [('cancel',CANCEL),('enter',ENTER),('back',BACK)]+[('key_'+str(k),k) for k in (SCROLL_UP,SCROLL_DOWN,HISTORY_UP,HISTORY_DOWN)]:
  label('input_'+name);ld(key);ret()
 for name in ('mode','right','left','up','down'):
  label('input_'+name);call('edit_'+name);zero();ret()

 # SDCC call(0) event API: uint mode, struct input_event * (10 bytes).
 # Validate ownership, mode, destination and pointer coordinates BEFORE
 # consuming a sample or touching the caller's event / OAM.
 label('sd_input_read');call('terminal_owner');jc('sd_fail')
 hl(2);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_fail')
 emit(0x78);cp(3);jnc('sd_fail');emit(0x2a,0x66,0x6f,0x7c);cp(0xd0);jc('sd_fail');cp(0xe0);jnc('sd_fail')
 emit(0x7d,0xc6,SIZE-1,0x7c,0xce,0);cp(0xe0);jnc('sd_fail')
 ldhget(0x40);emit(0xe6,0x80);jz('sd_fail')
 emit(0x78);cp(POINTER);jnz('input_regular')
 # Event x/y are offsets 5/6. Return the visible hotspot with the click.
 emit(0xe5);de(5);emit(0x19,0x2a,0x47,0x7e,0x4f);call('pointer_validate');emit(0xe1);jc('sd_fail')
 emit(0xe5);ld(POINTER);emit(0xf5);call('pointer_present');jp('input_store')
 label('input_regular');emit(0xe5,0xf5);call('stdin_frame');call('input_sample')
 label('input_store')
 # Saved mode and event pointer; sample registers survive this pop.
 emit(0xf1,0xe1,0xf5)
 ld(SOURCE_PAD);emit(0x22);get(KEYS);emit(0x22,0x78,0x22,0x79,0x22);zero();emit(0x22)
 # HL points to x/y. Preserve coordinates only in pointer mode.
 emit(0xf1);cp(POINTER);jz('input_pointer_fields')
 cp(TEXT);jz('input_text_fields')
 label('input_no_pointer');zero();emit(0x22,0x22,0x22,0x22,0x77);jp('input_ok')
 label('input_pointer_fields');emit(0x23,0x23);get(KEYS);emit(0xe6,0xb0,0x22,0x78,0xe6,0xb0,0x22,0x79,0xe6,0xb0,0x77);jp('input_ok')
 label('input_text_fields');emit(0x78,0xb7);jz('input_no_pointer')
 emit(0xe5);get(KEYS);call('input_key');emit(0xe1,0x2b,0x77,0x23);jp('input_no_pointer')
 label('input_ok');de(0);ret()

 # Only the keyboard status/grid (rows 11..15); keep rest of screen.
 label('sd_keyboard_show');call('terminal_owner');jc('sd_fail')
 call('keyboard_draw');call('term_refresh');jp('sd_result')
