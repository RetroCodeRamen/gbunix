"""Fixed-bank entry/return thunks for bounded bank-15 leaf services.

Resident caller must own ROM bank 1. Only the generated entry thunks may
map the service bank; timer IRQ is fixed. Service code may never yield,
switch ROM banks, call another thunk, or call arbitrary fixed helpers.
The builder checks labeled references against this whitelist.
"""
from kernel.rompack import SERVICE_BANK

ENTRIES=('color_init','color_clear','color_render','sd_rowcolor','sd_cellcolor','sd_namechar','txn_apply','message','vpid_state','vpid_ticks','vpid_turns','vnumber','printnum8','blockredo_commit','blockredo_apply','blockredo_sum','cover_validate')
FIXED_LEAVES=frozenset(('terminal_owner','sd_result','sd_fail','checkcache','txn_saveblock','puts','vchar','putc','blockaddr','capcheck','mapaddr','loadblock','load_staged_block','emptyblock','chain_next'))

def build_service_thunks(g):
    globals().update(g)
    for name in ENTRIES:
        label(name)
        emit(0xf5) # Preserve AF, including incoming carry.
        ld(SERVICE_BANK&255);put(0x2000)
        ld(SERVICE_BANK>>8);put(0x3000)
        emit(0xf1)
        call('service_'+name)
        jp('service_return')
    label('service_return')
    emit(0xf5)
    ld(1);put(0x2000);zero();put(0x3000)
    emit(0xf1);ret()

def validate_references(fix,labels,service_start,service_end,thunk_start,thunk_end):
    """Prevent cross-bank symbolic calls/data references and nested entries."""
    for pos,name in fix:
        target=labels[name]
        in_service=service_start<=pos<service_end
        target_service=service_start<=target<service_end
        if in_service:
            assert target_service or (target<0x4000 and name in FIXED_LEAVES), (hex(pos),name,"unsafe service reference")
        elif target_service:
            assert thunk_start<=pos<thunk_end and name in {'service_'+e for e in ENTRIES}, (hex(pos),name,"service entry outside thunk")
