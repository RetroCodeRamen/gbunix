"""Boot real CGB ROMs in PyBoy from interrupted SM83 transactions."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test_replace import Trace, BASE, J, replace, verify
from tools.save_tool import import_file
from tools.capture_screenshots import wait,shell_has

for profile,size,marker in [('',131072,0),('-32k',32768,49)]:
    s = bytearray(BASE)
    s[6] = marker
    old,new = b'old'*400,bytes(range(224))
    s = import_file(import_file(s,'keep',b'unrelated'*11),'note',old)
    c = Trace(bytearray(s))
    c.enabled = True
    c.sp = 0xd000
    c.m[0xc00e] = 4
    c.m[0xcb7e] = marker or 241
    c.trace = []
    assert replace(c,'note',new)==0
    at = c.trace.index((J,0xa6))
    for cut in (at,at+1,at+75,len(c.trace)-1):
        image = bytearray(s[:size])
        for offset,value in c.trace[:cut]:
            image[offset] = value
        with TemporaryDirectory() as tmp:
            rom = Path(tmp)/'reboot.gbc'
            rom.write_bytes(Path('dist/gbunix-'+_TV+profile+'.gbc').read_bytes())
            save = Path(str(rom)+'.ram')
            save.write_bytes(image)
            g = PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
            try:
                g.set_emulation_speed(0)
                wait(g,lambda:shell_has(g,'G-Shell ready.'),'recovered shell')
                assert not g.memory[0xcb27]
            finally:
                g.stop()
            assert verify(save.read_bytes(),old if cut==at else new)==(4 if cut==at else 2)
    print('PASS: PyBoy',size,'bytes SRAM, old before marker, new at marker, mid-block and mid-reclaim')
