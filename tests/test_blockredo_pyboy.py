"""Actual CGB boot after interrupted ordinary chained transactions."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test_blockredo import BASE,KEEP,MARK,data,expected
from tests.test_replace import Trace
from tests.test_slice import abi
from tests.test_chains import seek,write
from tools.save_tool import import_file,inspect
from tools.capture_screenshots import wait,shell_has

for profile,size,cap in [('',131072,0),('-32k',32768,49)]:
    for old,pos,payload,marker in [(data(47),47,data(70),0xac),
                                    (data(300),80,data(40),0xab),
                                    (data(504),504,data(80),0xac)]:
        s=bytearray(BASE);s[6]=cap
        s=import_file(import_file(s,'keep',KEEP),'note',old)
        c=Trace(bytearray(s));c.enabled=True;c.sp=0xd000
        c.m[0xc00e]=4;c.m[0xcb7e]=cap or 241
        SP=c.sp
        assert abi(c,0,path='note')==(0,0) and seek(c,pos)==(0,0)
        c.trace=[];assert write(c,payload)==(len(payload),0)
        assert (c.bank,c.rombank,c.sp)==(0,1,SP)
        at=c.trace.index((MARK,marker))
        # Pre-commit, committed, partially applied and before marker clear.
        for cut in sorted(set((at,at+1,at+2,len(c.trace)-1))):
            image=bytearray(s[:size])
            for offset,value in c.trace[:cut]:image[offset]=value
            with TemporaryDirectory() as tmp:
                rom=Path(tmp)/'reboot.gbc'
                rom.write_bytes(Path('dist/gbunix-'+_TV+profile+'.gbc').read_bytes())
                save=Path(str(rom)+'.ram');save.write_bytes(image)
                g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
                try:
                    g.set_emulation_speed(0)
                    wait(g,lambda:shell_has(g,'G-Shell ready.'),'ordinary redo boot')
                    assert not g.memory[0xcb27]
                finally:g.stop()
                result=save.read_bytes()
                records,_,errors=inspect(result);assert not errors,errors
                assert {n:v for n,_,v in records.values()}=={'note':expected(old,pos,payload,0 if cut==at else len(payload)),'keep':KEEP}
                assert result[MARK]==0
        print('PASS PyBoy',size,hex(marker),len(old),pos,'four cuts',flush=True)
