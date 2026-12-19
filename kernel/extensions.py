"""0.2.2 overlay commands and bounded IR hardware primitives."""
from kernel.state import BACKGROUND_ACTIVE
def build_extensions(g):
 globals().update(g)
 # A = immutable ROM id; calculate additive fingerprint of base text.
 label('basecheck'); call('legacy_text'); emit(0x0e,0); label('basecheckloop'); emit(0x2a,0xb7); jz('basecheckdone'); emit(0x81,0x4f); jp('basecheckloop'); label('basecheckdone'); emit(0x79); ret()
 # validate loaded cover against expected owner, original ROM text, and payload.
 # patch command subcommand parser; shift ARG to target path.
 label('do_patch'); get(BACKGROUND_ACTIVE);emit(0xb7);jnz('bg_restricted'); call('getarg'); emit(0x7d); put(SOURCE); emit(0x7c); put(0xcb10)
 label('psplit'); emit(0x7e,0xb7); jz('parg'); cp(32); jz('pspace'); emit(0x23); jp('psplit'); label('pspace'); emit(0x36,0,0x23); label('parg'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1)
 # Table dispatch shares the argument reload/compare across subcommands.
 hl('patch_table')
 label('patch_lookup');emit(0x2a,0x5f,0x2a,0x57,0x7a,0xb3);jz('patch_nomatch');emit(0xe5)
 get(SOURCE);emit(0x6f);get(0xcb10);emit(0x67);call('strcmp');emit(0xe1);jz('patch_match')
 emit(0x23,0x23);jp('patch_lookup')
 label('patch_match');emit(0x2a,0x66,0x6f,0xe9)
 label('patch_nomatch');printstr('patchusage');ret()
 label('patch_table')
 for sub in ['stage','commit','factory','restore','discard','status','list','history','rollback','safe','normal','verify','gc','reset','show']:
  word('p_'+sub);word('patch_'+sub)
 word(0)
 # Resolve immutable file only. Existing user shadows cannot be patched.
 label('ptarget'); call('getarg'); emit(0x7e,0xb7); jz('ptargetbad'); call('resolve'); jc('ptargetbad'); cp(N); jc('ptargetbad'); cp(VSTART); jnc('ptargetbad'); put(PATCHID); get(PARENT); cp(ROOT); jz('ptarget_normal'); cp(ROMVIEW); jnc('ptargetbad'); label('ptarget_normal'); get(PATCHID); call('type'); cp(1); jnz('ptargetbad'); zero(); ret(); label('ptargetbad'); emit(0x37); ret()
 label('patch_stage'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); label('pstagesplit'); emit(0x7e,0xb7); jz('patchinvalid'); cp(32); jz('pstagespace'); emit(0x23); jp('pstagesplit'); label('pstagespace'); emit(0x36,0,0x23,0x7d); put(CONTENT); emit(0x7c); put(CONTENT+1); call('ptarget'); jc('patchinvalid'); call('getcontent'); emit(0x7e,0xb7); jz('patchinvalid'); call('resolve'); jc('patchinvalid'); cp(N); jnc('patchinvalid'); put(TARGET); call('type'); cp(1); jnz('patchinvalid'); get(TARGET); jp('stage_chain'); label('stage_install'); get(PATCHID); call('patchaddr'); emit(0x23,0x7e); put(POLD); get(PNEW); emit(0x77); get(PATCHID); call('patchaddr'); emit(0x46); get(POLD); emit(0xb8); jz('stage_nofree'); call('chain_free'); label('stage_nofree'); printstr('staged'); ret()
 label('patch_commit'); jp('history_commit')
 label('patch_factory'); call('ptarget'); jc('patchinvalid'); get(PATCHID); put(DID); call('factorydata'); call('puts'); ret()
 label('patch_restore'); jp('history_restore')
 label('patch_discard'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('ptarget'); jc('patchinvalid'); get(PATCHID); call('patchaddr'); emit(0x23,0x7e); put(POLD); zero(); emit(0x77); get(PATCHID); call('patchaddr'); emit(0x46); get(POLD); emit(0xb8); jz('discard_nofree'); call('chain_free'); label('discard_nofree'); printstr('discarded'); ret()
 label('patchclose'); hl(FDS); emit(0x06,16); label('patchcloseloop'); zero(); emit(0x22,0x05); jnz('patchcloseloop'); ret()
 label('patch_status'); call('ptarget'); jc('patchinvalid'); get(PATCHID); call('patchaddr'); emit(0x7e,0xb7); jz('statusfactory'); printstr('statusactive'); jp('statusstage'); label('statusfactory'); printstr('statusbase'); label('statusstage'); get(PATCHID); call('patchaddr'); emit(0x23,0x7e,0xb7); jz('statusnostage'); printstr('statusstaged'); ret(); label('statusnostage'); printstr('statusclean'); ret()
 label('patch_list'); ld(N); put(PATCHID); zero(); put(PMODE); label('patchlistloop'); get(PATCHID); call('patchaddr'); emit(0x2a,0xb6); jnz('patchlistshow'); get(PATCHID); call('histaddr'); emit(0x2a,0xb6,0x23,0xb6); jz('patchlistnext'); label('patchlistshow'); ld(1); put(PMODE); get(PATCHID); call('printpath'); ld(10); call('putc'); label('patchlistnext'); get(PATCHID); emit(0x3c); put(PATCHID); cp(VSTART); jc('patchlistloop'); get(PMODE); emit(0xb7); jnz('patchlistdone'); printstr('patchnone_text'); label('patchlistdone'); ret()
 for n,msg in [('patchinvalid','Invalid patch path.'),('patchfull','Patch pool full.'),('patchnone','No staged patch.'),('patchcorrupt','Patch check failed.')]:
  label(n); printstr(n+'_msg'); ret(); string(n+'_msg',msg)
 # Report actual allocated pool blocks, not just filesystem records.
 label('do_df');call('pool_count');put(PMODE); printstr('df_head'); get(PMODE); call('printnum8'); ld(47); call('putc'); get(CAPEND); emit(0x3d); call('printnum8'); printstr('df_tail'); ret()
 string('df_head','Pool blocks used:\n'); string('df_tail','\n512B per block\n504B/block payload')
 # IR primitives: sample after warm-up, LED pulse ~90us at normal speed; no continuous LED.
 label('ir_led'); emit(0xb7); jz('ir_off'); ld(1); ldhput(0x56); emit(0x06,16); label('ir_pulsewait'); emit(0x05); jnz('ir_pulsewait'); label('ir_off'); zero(); ldhput(0x56); ret()
 label('ir_sample'); ld(0xc0); ldhput(0x56); bc(14000); label('ir_warm'); emit(0x0b,0x78,0xb1); jnz('ir_warm'); ldhget(0x56); emit(0xe6,2,0x47); zero(); ldhput(0x56); emit(0x78,0xee,2,0xb7); ret()
 label('do_ir'); get(BACKGROUND_ACTIVE);emit(0xb7);jnz('bg_restricted'); call('getarg'); emit(0x7d); put(SOURCE); emit(0x7c); put(0xcb10); label('irsplit'); emit(0x7e,0xb7); jz('irarg'); cp(32); jz('irspace'); emit(0x23); jp('irsplit'); label('irspace'); emit(0x36,0,0x23); label('irarg'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1)
 for sub in ('send','recv'):
  get(SOURCE); emit(0x6f); get(0xcb10); emit(0x67); de('ir_'+sub+'_cmd'); call('strcmp'); jz('ir_'+sub)
 get(SOURCE); emit(0x6f); get(0xcb10); emit(0x67); de('ir_pulse_cmd'); call('strcmp'); jz('ir_testpulse'); call('ir_sample'); emit(0xb7); jz('ir_idle'); printstr('ir_seen'); ret(); label('ir_idle'); printstr('ir_dark'); ret(); label('ir_testpulse'); ld(1); call('ir_led'); printstr('ir_sent'); ret()
 from kernel.infrared import build_ir_transfer
 build_ir_transfer(g)
 for n,t in {'p_stage':'stage','p_commit':'commit','p_factory':'factory','p_restore':'restore','p_discard':'discard','p_status':'status','p_list':'list','p_history':'history','p_rollback':'rollback','p_safe':'safe','p_normal':'normal','p_verify':'verify','p_gc':'gc','p_reset':'reset','p_show':'show','patchusage':'patch stage/commit\nhistory/rollback/show\nfactory/restore\ndiscard/status/list\nsafe/normal/verify/gc\nreset yes (safe)','staged':'Patch staged.','activated':'Patch active.','restored':'Factory restored.','discarded':'Stage discarded.','statusactive':'Active: cover\n','statusbase':'Active: ROM\n','statusstaged':'Staged: yes','statusclean':'Staged: no','patchnone_text':'No patches.','ir_send_cmd':'send','ir_recv_cmd':'recv','ir_pulse_cmd':'pulse','ir_seen':'IR light detected.','ir_dark':'IR idle.','ir_sent':'IR pulse sent.'}.items(): string(n,t)
