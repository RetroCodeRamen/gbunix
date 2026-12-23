#!/usr/bin/env python3
"""Capture real CGB frames for a release README, using only PyBoy + its NumPy dependency.

Run with the matching ROM/demo save available in the repository root.
Scenarios cover the 0.6 milestone; update them as the UI evolves.
No changes to the source save, no injected commands, no drawn mockups.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile
import zlib
from pyboy import PyBoy

ROOT=Path(__file__).resolve().parents[1]
# ROM banner (contract C-027f P6; same rule as tools/version.py BANNER_B).
BANNER_B=('TanuX '+(ROOT/'VERSION').read_text().strip()).encode()
KEYS='qwertyuiopasdfghjkl zxcvbnm.,/1234567890'

def tiles(g):
    return b''.join(bytes(g.memory[0,0x9800+32*y:0x9800+32*y+20]) for y in range(18))

# The TanuX boot splash is the only state with the LCD on and LCDC bit 4
# clear (signed tiles at 9000h); see kernel/splash.py.
SPLASH_LCDC=0x81

def splash_visible(g):
    return g.memory[0xff40]==SPLASH_LCDC

def press_start(g,hold=8):
    """Press and release A at the TanuX splash, as a user does after power-on."""
    assert splash_visible(g),'TanuX splash is not displayed'
    g.button_press('a')
    g.tick(hold,False)
    assert splash_visible(g),'splash continued while A was still held'
    g.button_release('a')
    for _ in range(60):
        g.tick(1,False)
        if not splash_visible(g):
            break
    else:
        raise AssertionError('TanuX splash did not continue after A was released')

def wait(g,predicate,description,frames=1800,splash=True):
    """Tick until predicate. A normal boot stops at the TanuX splash; unless
    splash=False, press and release A there explicitly, like the user."""
    for _ in range(frames//5):
        g.tick(5,False)
        if predicate():
            return
        if splash and splash_visible(g):
            press_start(g)
    raise AssertionError(description+': '+repr(tiles(g)))

def boot_recovery(g):
    """Intentionally bypass automatic init in current-ROM recovery tests.
    Held B is the recovery chord: the TanuX splash must not appear."""
    g.button_press('b')
    wait(g,lambda:(splash_visible(g) and 'splash') or (g.memory[0xc9da] in (3,4,5,6,7,8) and tiles(g).startswith(BANNER_B)),'ROM recovery boot',splash=False)
    assert not splash_visible(g),'TanuX splash shown while B was held'
    g.tick(10,False)
    g.button_release('b')
    g.tick(10,False)

def tap(g,name):
    g.button(name,8)
    g.tick(20,False)

def type_command(g,text):
    assert g.memory[0xc000]==0
    pages=(KEYS,KEYS.upper(), "!@#$%^&*()-_=+[]{}; " + "'\":<>?\\|`~" + "0123456789")
    assert len(text)<=37 and all(len(p)==40 for p in pages)
    for ch in text:
        for _ in range(3):
            page=pages[g.memory[0xc002]]
            if ch in page:break
            tap(g,'select')
        else:raise AssertionError('character not available: '+ch)
        target=page.index(ch)
        for _ in range(40):
            cur=g.memory[0xc001]
            if cur==target:
                break
            tap(g,'right' if (target-cur)%40<=20 else 'left')
        else:
            raise AssertionError('cursor never reached '+ch)
        tap(g,'a')
    assert bytes(g.memory[0xc020:0xc020+len(text)])==text.encode()
    while g.memory[0xc002]!=0:tap(g,'select')
    tap(g,'start')

def shell_has(g,text):
    return text.encode() in tiles(g)[40:180]

def png_chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)

def capture(g,out,name,predicate):
    # Let the frame settle, then request real LCD rendering. Rendered frames
    # are copied directly from PyBoy, not reconstructed from VRAM tile text.
    wait(g,predicate,name)
    for _ in range(120):
        g.tick(1,True)
        if predicate() and g.memory[0xff4f]&1==0:
            # Screen buffer contains the completed preceding LCD frame.
            g.tick(1,True)
            if predicate():
                break
    else:
        raise AssertionError('could not render '+name)
    pixels=g.screen.ndarray.copy()
    assert pixels.shape==(144,160,4),pixels.shape
    rgb=pixels[:,:,:3].copy()
    colors=len(set(map(tuple,rgb.reshape(-1,3).tolist())))
    assert colors>=2,(name,colors)
    raw=b''.join(b'\0'+r.tobytes() for r in rgb)
    png=b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',160,144,8,2,0,0,0))+png_chunk(b'IDAT',zlib.compress(raw,9))+png_chunk(b'IEND',b'')
    file=out/(name+'.png')
    file.write_bytes(png)
    print(f'{file.name}: 160x144, {colors} RGB colors, {len(png)} bytes',flush=True)
    return {'file':file.name,'sha256':hashlib.sha256(png).hexdigest(),'colors':colors}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version',default='0.6.0')
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    rom=ROOT/'dist'/f'gbunix-{a.version}.gbc'
    save=ROOT/'dist'/f'gbunix-{a.version}-demo.sav'
    out=a.output or ROOT/'docs'/'screenshots'/a.version
    out.mkdir(parents=True,exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)/'capture.gbc'
        shutil.copyfile(rom,work)
        shutil.copyfile(save,str(work)+'.ram')
        g=PyBoy(str(work),window='null',cgb=True,sound_emulated=False)
        try:
            g.set_emulation_speed(0)
            banner=f'GB/UNIX ALPHA {a.version}'.encode()
            wait(g,lambda:tiles(g).startswith(banner),'boot')
            g.tick(30,False)
            type_command(g,'procdemo')
            wait(g,lambda:shell_has(g,'P1: peer exit 7'),'IPC shell')
            g.tick(30,False)
            results.append(capture(g,out,'shell-ipc',lambda:tiles(g).startswith(banner) and shell_has(g,'P1: peer exit 7')))
            type_command(g,'ls /')
            g.tick(60,False)
            results.append(capture(g,out,'filesystem',lambda:tiles(g).startswith(banner) and shell_has(g,'home')))
            type_command(g,'cat /proc/meminfo')
            results.append(capture(g,out,'meminfo',lambda:shell_has(g,'WRAM: 32 KiB') and shell_has(g,'R used:')))
            g.tick(30,False)
            type_command(g,'cat /proc/rominfo')
            results.append(capture(g,out,'rominfo',lambda:shell_has(g,'ROM: 00032 KiB') and shell_has(g,'Mapper: MBC5')))
            g.tick(30,False)
            type_command(g,'bg /usr/bin/topworker')
            wait(g,lambda:shell_has(g,'Started PID 2'),'worker 2')
            g.tick(30,False)
            type_command(g,'bg /usr/bin/topworker')
            wait(g,lambda:shell_has(g,'Started PID 3'),'worker 3')
            g.tick(30,False)
            type_command(g,'ps')
            results.append(capture(g,out,'ps',lambda:shell_has(g,'PID S NAME') and shell_has(g,'topworker')))
            g.tick(30,False)
            type_command(g,'cat /proc/2/status')
            results.append(capture(g,out,'proc-status',lambda:shell_has(g,'Name: topworker') and shell_has(g,'Turns:')))
            g.tick(30,False)
            type_command(g,'gbtop')
            wait(g,lambda:tiles(g).startswith(b'GBTOP 0.5') and all(tiles(g)[20*y+15:20*y+20]==b'topwo' for y in (7,8)),'four task monitor')
            g.tick(360,False)
            results.append(capture(g,out,'gbtop',lambda:tiles(g).startswith(b'GBTOP 0.5') and all(tiles(g)[20*y+15:20*y+20]==b'topwo' for y in (7,8))))
            g.button_press('select');g.tick(80,False);g.button_release('select');g.tick(80,False)
            results.append(capture(g,out,'gbtop-kill',lambda:b'Kill worker?' in tiles(g)[220:240]))
            g.button_press('b');g.tick(80,False);g.button_release('b')
            wait(g,lambda:shell_has(g,'Monitor closed.'),'monitor exit')
            g.tick(30,False)
            type_command(g,'bgstop')
            wait(g,lambda:shell_has(g,'Background stopped.'),'stop jobs')
            g.tick(30,False)
            type_command(g,'edit sample.txt')
            results.append(capture(g,out,'editor',lambda:tiles(g).startswith(b'GB/UNIX EDIT') and b'alpha' in tiles(g)[40:260]))
            tap(g,'start')
            wait(g,lambda:shell_has(g,'Saved.'),'editor exit')
            g.tick(30,False)
            type_command(g,'termdemo')
            results.append(capture(g,out,'terminal-menu',lambda:tiles(g).startswith(b'GB/UNIX MENU')))
        finally:
            g.stop(save=False)
    (out/'capture.json').write_text(json.dumps({'version':a.version,'rom_sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),'demo_save_sha256':hashlib.sha256(save.read_bytes()).hexdigest(),'screenshots':results},indent=2)+'\n')
    print('PASS: captured actual rendered CGB screenshots from '+a.version)

if __name__=='__main__':
    main()
