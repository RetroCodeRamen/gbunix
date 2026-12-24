"""Cold boot actual ROM from prepared cover and partial reclamation cuts."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test_replace import Trace
from tests.test_coverredo import seed,PATH,MARK
from tools.save_tool import inspect
from tools.capture_screenshots import wait,shell_has,splash_visible,press_start
from tests.test_slice import abi
for profile,size,cap in [('',131072,0),('-32k',32768,49)]:
    s=bytearray(seed(b'O'*515));s[6]=cap
    # Initialize monitor UI through instruction harness; keep actual capacity marker.
    c=Trace(bytearray(s));c.rom=Path('dist/gbunix-'+_TV+profile+'.gbc').read_bytes();c.m[:32768]=c.rom[:32768]
    c.boot();c.trace=[];assert c.command('patch stage '+PATH+' new')=='Patch staged.'
    rid,_=abi(c,6,path=PATH);ptr=0x1f00+2*(rid-112)
    at=c.trace.index((MARK,0xad))
    for cut in (at,at+1,at+3,len(c.trace)-1):
        image=bytearray(s[:size])
        for off,val in c.trace[:cut]:image[off]=val
        with TemporaryDirectory() as td:
            p=Path(td)/'reboot.gbc';p.write_bytes(c.rom)
            ram=Path(str(p)+'.ram');ram.write_bytes(image)
            g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
            try:
                g.set_emulation_speed(0)
                ready=lambda:shell_has(g,'G-Shell ready.')
                wait(g,lambda:splash_visible(g) or ready(),'cover replay splash or shell',splash=False)
                if splash_visible(g):
                    # LCD enable can precede the initial released-A sample.
                    # Give the initial release time to be observed, then
                    # require one fresh press and release (no retries).
                    g.tick(3,False)
                    assert splash_visible(g)
                    press_start(g)
                wait(g,ready,'cover replay boot',splash=False)
                assert not g.memory[0xcb27]
            finally:g.stop()
            result=ram.read_bytes();assert not inspect(result)[2] and not result[MARK]
            assert result[ptr+1]==(s[ptr+1] if cut==at else c.sram[ptr+1])
    print('PASS PyBoy cover stage',size,'four cuts',flush=True)
