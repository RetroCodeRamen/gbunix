"""Independently compiled event client driven by real PyBoy joypad input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from tests.test import CPU,rom
from tools.capture_screenshots import wait,tiles,shell_has,type_command
from tools.save_tool import import_file
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'

source=r"""
#include "input.h"
#include "gfx.h"
#include "process.h"
#include <stdio.h>
static gb_input_event ev;
static unsigned char arrow[16]={0x80,0x80,0xc0,0x40,0xe0,0x20,0xf0,0x10,0xf8,0x08,0xfc,0x04,0xc0,0x40,0x80,0x80};
static void title(const char *s){
    unsigned i=0;gb_clear();while(*s)gb_cell(0,i++,*s++);gb_refresh();
}
int main(void){
    unsigned i;
    if(sizeof(ev)!=10)return 1;
    title("PAD");
    do{if(gb_input_read(GB_INPUT_PAD,&ev))return 2;}while(!(ev.pressed&GB_A));
    if(ev.source!=GB_INPUT_SOURCE_PAD || ev.key||ev.buttons)return 3;
    for(i=0;i<4;i++){
        if(gb_input_read(GB_INPUT_PAD,&ev)||!(ev.held&GB_A)||ev.pressed)return 4;
    }
    do{if(gb_input_read(GB_INPUT_PAD,&ev))return 5;}while(!(ev.released&GB_A));
    title("TEXT");
    if(gb_keyboard_show())return 6;
    do{if(gb_input_read(GB_INPUT_TEXT,&ev))return 7;}while(!ev.key);
    if(ev.key!='q')return 8;
    title("TEXT Q");
    if(gb_keyboard_show())return 9;
    do{
        if(gb_input_read(GB_INPUT_TEXT,&ev))return 10;
        if(ev.pressed&15 || ev.pressed&GB_SELECT)if(gb_keyboard_show())return 11;
    }while(!ev.key);
    if(ev.key!='W')return 12;
    title("TEXT W");
    do{if(gb_input_read(GB_INPUT_TEXT,&ev))return 13;}while(!ev.key);
    if(ev.key!=GB_KEY_ENTER)return 14;
    if(gb_tiles(255,1,arrow)||gb_gfx_show(1))return 15;
    ev.x=159;ev.y=143;
    do{if(gb_input_read(GB_INPUT_POINTER,&ev))return 16;}while(!(ev.button_down&GB_POINTER_PRIMARY));
    if(ev.x!=159||ev.y!=143||!(ev.buttons&GB_POINTER_PRIMARY))return 17;
    for(i=0;i<4;i++){
        if(gb_input_read(GB_INPUT_POINTER,&ev)||ev.button_down)return 18;
    }
    do{if(gb_input_read(GB_INPUT_POINTER,&ev))return 19;}while(!(ev.button_up&GB_POINTER_PRIMARY));
    if(gb_gfx_show(0))return 20;
    gb_clear();gb_refresh();puts("Input event probe OK");return 0;
}
"""
with TemporaryDirectory() as td:
    tmp=Path(td);src=tmp/'eventprobe.c';src.write_text(source)
    app=build(src,compiler)
    save=import_file(CPU().boot().sram,'eventprobe',app,117)
    for suffix in ('','-32k'):
        # Save header determines available capacity: generate matching geometry.
        image=bytearray(rom);image[0x149]=3 if suffix else 4
        image[0x14d]=(-sum(image[0x134:0x14d])-25)&255
        image[0x14e:0x150]=bytes(2);image[0x14e:0x150]=(sum(image)&65535).to_bytes(2,'big')
        if suffix:
            # Model the same initial metadata with the explicit 32K capacity.
            base=bytearray(save[:32768]);base[6]=49
        else:base=save
        path=tmp/('input'+suffix+'.gbc');path.write_bytes(image);path.with_suffix('.gbc.ram').write_bytes(base)
        g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        try:
            wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
            g.tick(30,False);type_command(g,'eventprobe')
            def screen(s):wait(g,lambda:tiles(g).startswith(s),str(s))
            screen(b'PAD');g.tick(8,False)
            # Cursor selection is a test fixture, not synthetic input: all
            # actual movement, shift, typing, click and release use JOYP.
            g.memory[0xc001]=0;g.memory[0xc002]=0
            g.button_press('a');g.tick(14,False);g.button_release('a')
            screen(b'TEXT');g.tick(8,False)
            g.button('a',5);g.tick(12,False);screen(b'TEXT Q')
            g.button('right',5);g.tick(10,False)
            g.button('select',5);g.tick(10,False)
            g.button('a',5);g.tick(12,False);screen(b'TEXT W')
            g.button('start',5);g.tick(10,False)
            wait(g,lambda:g.memory[0xff40]&8 and g.memory[0xfe01]==167 and g.memory[0xfe00]==159,'logical pointer')
            g.button_press('a');g.tick(14,False);g.button_release('a')
            wait(g,lambda:shell_has(g,'Input event probe OK'),'client passed')
            assert not g.memory[0xcb83]
        finally:g.stop(save=False)
        print('PASS independently compiled PAD/TEXT/POINTER client and real held/release input',suffix or '128k')
