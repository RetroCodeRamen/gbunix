#!/usr/bin/env python3
"""Banked GBX sample: independently linked overlays, explicit far calls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from c_sdk.app_sdk import App, pack_banked, PUTS, FAR_CALL, BANK_ALLOC, BANK_FREE

def demo(segmented=False):
    # Primary bank, calls the second bank; it calls the third and returns.
    a=App(); a.emit(0x06,2); a.address(0x21,0xd000); a.address(0xcd,FAR_CALL); a.address(0xda,'fail'); a.emit(0xfe,42); a.address(0xc2,'fail')
    a.address(0xcd,BANK_ALLOC);
    if segmented: a.address(0xda,'fail')
    else: a.emit(0xfe,4); a.address(0xc2,'fail')
    a.emit(0x47); a.address(0xcd,BANK_FREE); a.address(0xda,'fail')
    a.address(0x21,'msg'); a.address(0xcd,PUTS); a.emit(0xaf,0xc9); a.label('fail'); a.emit(0x3e,1,0xc9); a.text('msg','Bank 1 restored')
    b=App(); b.address(0x21,'msg'); b.address(0xcd,PUTS); b.emit(0x06,3); b.address(0x21,0xd000); b.address(0xcd,FAR_CALL); b.address(0xda,'fail'); b.emit(0xfe,41); b.address(0xc2,'fail'); b.address(0x21,'back'); b.address(0xcd,PUTS); b.emit(0x3e,42,0xc9); b.label('fail'); b.emit(0x3e,1,0xc9); b.text('msg','Bank 2\n'); b.text('back','Bank 2 restored\n')
    c=App(); c.address(0x21,'msg'); c.address(0xcd,PUTS); c.emit(0x3e,41,0xc9); c.text('msg','Bank 3\n')
    if segmented:
        from c_sdk.segmented import pack
        return pack([a.finish(),b.finish(),c.finish()])
    return pack_banked([a.raw(),b.raw(),c.raw()])

if __name__=='__main__':
    from pathlib import Path
    Path('apps/fardemo').write_bytes(demo())
