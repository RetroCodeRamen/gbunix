#!/usr/bin/env python3
"""Offline measured cartridge resource report for the v10 filesystem.
WRAM reservations describe the current kernel architecture, not heap usage.
"""
from pathlib import Path
import argparse,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.version import VERSION as _TV
from kernel import proctable as T, stack as S
from c_sdk import gbx
from tools.save_tool import inspect,record,N,ROMRECS,FLAG_DIRECT,FLAG_SPILL,FACTORY_END
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--version',default=_TV)
 args=p.parse_args()
 rom=(ROOT/'dist'/f'gbunix-{args.version}.gbc').read_bytes()
 assert len(rom)==(32768<<rom[0x148]) and rom[0x147]==0x1b and rom[0x149]==4
 assert (sum(rom[:0x14e])+sum(rom[0x150:]))&65535==int.from_bytes(rom[0x14e:0x150],'big')
 apps=[f for f in (ROOT/'apps').iterdir() if f.is_file() and f.read_bytes()[:3]==b'GBX']
 report={'version':args.version,'rom':{'bytes':len(rom),'banks':len(rom)//16384,'mapper':'MBC5','sha256':hashlib.sha256(rom).hexdigest(),'legacy_directory_nodes':len(ROMRECS),'legacy_directory_capacity':64,'factory_directory_nodes':len(apps),'factory_view_alias_directories':9,'total_rom_vfs_nodes':len(ROMRECS)+len(apps)+9},'factory_app_source':{'count':len(apps),'bytes':sum(f.stat().st_size for f in apps),'location':'GBUFS merged /usr/bin; /rom/usr/bin factory view; no duplicate payload'},'sram':{'bytes':131072,'banks':16,'metadata_bytes':8192,'blocks':240,'block_payload_bytes':504,'maximum_block_payload_bytes':120960,'directory_records':N,'record_bytes':64,'directory_bytes':N*64,'max_file_bytes':65520,'save_format':10,'inline_file_bytes':47},'saves':{},'wram':{'bytes':32768,'bank_bytes':4096,'group_reservations':{'0':'fixed kernel and active stack','1':'root / foreground','2-4':'child executable if live; otherwise loanable workspace','5':'loanable workspace in group','6':'context snapshots','7':'hook reservation'},'maximum_group_tasks':4,'lifecycle_fixed_wram_bytes':46,'process_identity_fixed_wram_bytes':9,'init_fixed_wram_bytes':9,'init_task_slots':0,'console_session_fixed_bytes':5,'command_history_context_bytes':1254,'command_history_slots':32,'command_history_slot_bytes':38,'launch_arg_context_bytes':152,'group_workspace_max_bytes':16384,'group_workspace_min_at_four_tasks_bytes':4096,'workspace_owner_fixed_wram_bytes':4,'additional_workspace_owner_bytes':3,'standalone_workspace_max_bytes':20480,'stack_reserved_bytes':256},'video':{'vram_bytes':16384,'banks':2,'font_vram_bytes':4096,'font_rom_bytes':1024,'palette_attribute_buffer_bytes':180},'limitations':['Reservation inventory, not measured stack/heap usage','User reported pre-graphics handheld success. Physical graphics validation pending.','No versioned covers for banked files; no double-speed mode','Inline files add payload beyond the block pool; record capacity fixed','Shared marker protects bounded replacement, publication, namespace, inline/delta block writes, promotion/link and cover stage/discard; larger writes may expose a committed prefix']}
 # Use the generated process layout rather than the historical four-slot map.
 w=report['wram']
 for key in ('lifecycle_fixed_wram_bytes','process_identity_fixed_wram_bytes','launch_arg_context_bytes','group_workspace_min_at_four_tasks_bytes','workspace_owner_fixed_wram_bytes','additional_workspace_owner_bytes'):
  w.pop(key,None)
 w.update(group_reservations={'0':'fixed kernel and active stack','1':'root / foreground','2-5':'pinned executable extents or exclusive whole-bank workspace','6':'pinned 256-byte context page per descriptor, saved FDs/CWD/paths/args','7':'hook reservation and shell history'},maximum_group_tasks=T.NDESC,context_page_bytes=T.STACK_PAGE,context_pages_bytes=T.STACK_PAGE*T.NDESC,process_table_fixed_bytes=T.TABLE_BYTES,context_bytes_per_descriptor=T.CONTEXT_BYTES,context_bank_free_bytes=0xe000-T.CTX_END,extent_granule_bytes=T.GRANULE)
 from c_sdk import segmented
 def runtime_image(p):
  blob=p.read_bytes();members=segmented.parse(blob) if blob[:4]==segmented.MAGIC else (blob,)
  imgs=[gbx.parse(m) for m in members]
  return {'file_bytes':len(blob),'primary_runtime_bytes':imgs[0].mem_len,'relocations':sum(len(i.relocs) for i in imgs),**({'segment_runtime_bytes':[i.mem_len for i in imgs],'extent_reservation_bytes':sum((i.mem_len+15)//16*16 for i in imgs)} if len(imgs)>1 else {})}
 report['factory_app_source']['runtime_images']={p.name:runtime_image(p) for p in apps}
 manifest=json.loads((ROOT/'dist'/'ROM-MANIFEST.json').read_text())
 report['sram'].update(replacement_limit=224,replacement_journal_body_bytes=243,overlay_namespace_flag_bytes=FLAG_DIRECT+0x1dff-FLAG_SPILL,overlay_namespace_flags_addressed=FACTORY_END-N,overlay_flag_spill_start="BDD6",overlay_flag_probe_reserved="BDFF/BFFF",directory_binding_bytes=6,inline_redo_max_bytes=47,block_delta_redo_max_bytes=224,block_delta_redo_reserved_blocks=0,shared_redo_marker_address="BE05")
 report['rom']['unused_vfs_ids']=255-N-report['rom']['total_rom_vfs_nodes']
 report['rom']['resident_layout']=json.loads((ROOT/'dist'/'KERNEL-LAYOUT.json').read_text())
 report['rom']['archive']={k:manifest[k] for k in ('format','index_bytes','payload_bytes','padding_bytes','font_offset','font_bytes')}
 report['rom']['banked_service_layout']=json.loads((ROOT/'dist'/'SERVICE-LAYOUT.json').read_text())
 report['video'].update(graphics_pattern_bytes=4096,graphics_map_bytes=1024,
                       graphics_attribute_bytes=1024,graphics_visible_cells=360,
                       graphics_fixed_wram_bytes=0)
 report['wram']['input_event_bytes_in_app']=10
 report['wram']['input_additional_fixed_bytes']=0
 report['wram']['input_sample_reused_fixed_bytes']=2
 report['wram']['banked_services_fixed_bytes']=0
 report['wram']['overlay_transaction_scratch_bytes']=11
 report['wram']['trusted_recovery_fixed_bytes']=1
 report['wram'].update(pipe_buffer_bytes=64,stream_metadata_bytes=19,stream_input_cache_bytes=32,emergency_chord_bytes=1,stack_check_fixed_bytes=5,stack_guard_bytes=4,
                     timer_frame_bytes=S.IRQ, preempt_frame_bytes=S.PREEMPT,
                     stack_non_irq_budget_bytes=256-S.GUARD-S.IRQ,
                     stack_preemption_budget_bytes=256-S.GUARD-S.IRQ-S.PREEMPT,
                     scheduler_preemption_fixed_bytes=3,
                     stack_integrity_bytes_inside_each_context=2)
 for variant in ('demo','full'):
  s=(ROOT/'dist'/f'gbunix-{args.version}-{variant}.sav').read_bytes()
  files,blocks,errors=inspect(s);assert not errors,errors
  used=sum(bool(record(s,i)[0]) for i in range(N))
  report['saves'][variant]={'files':len(files),'factory_executable_entries':len(apps),'sram_executable_entries':sum(par==N+5 and b[:3]==b'GBX' for name,par,b in files.values()),'blocks_used':len(blocks),'blocks_free':240-len(blocks),'free_block_payload_bytes':(240-len(blocks))*504,'inline_files':sum(not record(s,i)[12] for i in files),'inline_payload_bytes':sum(len(data) for i,(_,_,data) in files.items() if not record(s,i)[12]),'records_used':used,'records_free':N-used}
 report['blank_save']={'factory_executable_entries':len(apps),'blocks_used':0,'blocks_free':240,'free_block_payload_bytes':120960,'records_used':1,'records_free':N-1}
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
