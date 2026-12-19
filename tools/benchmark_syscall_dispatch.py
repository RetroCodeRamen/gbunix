"""Isolated SM83 RST prototype; never writes a shipping ROM or changes the ABI.

Compare CALL/JP with LD A,id/RST $28/JP/numbered pointer-table dispatch.
Only the stack-call ABI is exercised: raw register A arguments are incompatible.
All existing slots remain in the patched test image; net table savings below
are a projection, not savings claimed in the release.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,struct,statistics
from pyboy import PyBoy
from tests.test import P,rom,sym
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file
from tools.capture_screenshots import boot_recovery
from c_sdk.app_sdk import pack

CALLS=93
VECTOR=0x28
ID=(0x30ed-0x3000)//3
ITERATIONS=2048
def prototype():
    layout=json.loads((P/'dist/KERNEL-LAYOUT.json').read_text())
    entry=next(int(g['start'],16) for g in layout['fixed']['gaps'] if g['bytes']>=256)
    assert rom[VECTOR:VECTOR+3]==bytes(3)
    # cp count; jr nc fail; ld l,a; ld h,0; add hl,hl;
    # ld de,table; add hl,de; ld a,(hl+); ld h,(hl); ld l,a; jp hl;
    # fail: ld de,-1; ret
    code=bytearray.fromhex('fe5d300b6f260029110000192a666fe911ffffc9')
    # JR NC displacement targets the LD DE,-1 after JP HL.
    assert code[16]==0x11 and code[15]==0xe9
    code[3]=16-4
    table=entry+len(code);code[9:11]=struct.pack('<H',table)
    pointers=bytes(b for i in range(CALLS) for b in rom[0x3001+3*i:0x3003+3*i])
    assert len(pointers)==2*CALLS
    image=bytearray(rom)
    image[VECTOR:VECTOR+3]=bytes([0xc3])+struct.pack('<H',entry)
    image[entry:entry+len(code)+len(pointers)]=code+pointers
    image[0x14e:0x150]=bytes(2)
    image[0x14e:0x150]=struct.pack('>H',sum(image)&65535)
    return image,len(code)+len(pointers)+3

def program(numbered):
    call=bytes((0x3e,ID,0xef)) if numbered else bytes((0xcd,0xed,0x30))
    # Repeated actual SDCC call(0): field 0 is a word on the stack, DE result.
    body=bytearray.fromhex('210000e5')+call+bytearray.fromhex('e17ab3200021f0d035200023352000afc93e01c9')
    # Branch offsets from the byte immediately after each JR.
    fail=len(body)-3
    for pos,target in ((11,fail),(17,0),(21,0)):
        assert body[pos-1]==0x20,(pos,body.hex())
        body[pos]=(target-pos-1)&255
    assert len(body)<0xf0
    body.extend(bytes(0xf0-len(body)))
    body.extend(bytes((0,ITERATIONS//256)))
    return pack(bytes(body))

class DispatchBench(Bench):
    def step(self):
        # Harness extension for the candidate opcode only, same SM83 RST
        # semantics as hardware (push following PC; jump to fixed vector).
        if self.read(self.pc)==0xef:
            self.steps+=1
            self.pc+=1;self.push(self.pc);self.pc=VECTOR
            self.min_sp=min(self.min_sp,self.sp)
        else:super().step()

def instruction_run(image,data):
    c=DispatchBench(import_file(DispatchBench().boot().sram,'dispatch',data,117))
    c.rom=image;c.m[:32768]=image[:32768];c.boot()
    c.seed('dispatch');c.push(0xff80);c.pc=sym['execute']
    c.until(0xd000,maxsteps=6000000)
    c.reset_metrics();c.until(sym['native_return'],maxsteps=6000000)
    assert c.r[7]==0
    return c.metrics()

def frames(image,data):
    results=[]
    save=import_file(Bench().boot().sram,'dispatch',data,117)
    with TemporaryDirectory() as tmp:
        for i in range(3):
            path=Path(tmp)/f'probe{i}.gbc';path.write_bytes(image)
            Path(str(path)+'.ram').write_bytes(save)
            g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            frame=0;start=end=None
            def begin(_):
                nonlocal start
                start=frame
            def finish(_):
                nonlocal end
                end=frame
            try:
                boot_recovery(g)
                for name,fn in [('proc_run',begin),('native_return',finish)]:
                    addr=sym[name];g.hook_register(addr//16384,addr,fn,None)
                g.memory[0xc000]=8
                g.memory[0xc020:0xc029]=b'dispatch\0'
                g.button_press('start')
                for frame in range(1000):
                    g.tick(1,False)
                    if frame==8:g.button_release('start')
                    if end is not None:break
                assert start is not None and end is not None,(start,end)
                g.tick(20,False)
                assert g.memory[0xcb6a]==0
                results.append(end-start+1)
            finally:g.stop(save=False)
    return results

def main():
    image,size=prototype()
    baseline=program(False);candidate=program(True)
    # In addition to successful real call(0), prove an invalid number returns -1.
    c=DispatchBench();c.rom=image;c.m[:32768]=image[:32768];c.boot()
    c.wram[1][:4]=bytes((0x3e,255,0xef,0xc9))
    c.push(0xff80);c.pc=0xd000;c.until(0xff80)
    assert c.pair(1)==65535 and c.sp==0xd000
    result={'iterations':ITERATIONS,'caller_bytes_each':3,'current_table_bytes':CALLS*3,
        'prototype_dispatch_plus_vector_and_pointer_table_bytes':size,
        'projected_table_saving_only_if_all_slots_retired':CALLS*3-size,
        'call_jp':instruction_run(rom,baseline),'numbered_rst':instruction_run(image,candidate),
        'call_jp_frames':frames(rom,baseline),'numbered_rst_frames':frames(image,candidate),
        'note':'Prototype exercises stack-call ABI only; raw A argument ABI not compatible. Extra prototype bytes are not installed in release.'}
    print(json.dumps(result,indent=2))
    (P/'docs/benchmarks/syscall-dispatch-0.7.2.5.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
