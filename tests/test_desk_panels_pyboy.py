"""C-034c / C-051c: Desk's panels follow gfx_area, and the counter shows pages.

Instruction harness, real SDCC build of the unchanged desk.c (only the tile
patterns are left out, to make room for the test's grid). The platform calls
are replaced: tiles go into a grid that can be larger than the LCD, and a
script supplies the clicks. Each size is its own build with a constant
gfx_area: as run-time lookups the program would not fit the arena. At 20x18
and at 26x20 cells the test reads back both panels and their edges, no
cell left undrawn, the wallpaper's repeated column and row, the Tasks hit
box, the notice beside the counter, and the About card with its Close edge.
curses.h is run the same way, with its size from gb_console_size.

PyBoy, both SRAM profiles: the lower panel reads ` Desk   Tasks    1/1` with
two background jobs running (it used to count processes)."""
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from kernel.state import SCROLL, STACK_FAULT
from tests.test import CPU, P
from tools.capture_screenshots import wait, type_command, shell_has
from tools.save_tool import import_file, inspect
from tools.version import VERSION

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
SDK = P / 'c_sdk' / 'sdcc'
PANEL = ' Desk   Tasks    1/1'

HEAD = r'''
#include "gfx.h"
#include "mouse.h"
#include "process.h"
#include <unistd.h>
#undef gfx_area
#undef gb_tiles
#undef gb_tile_row
#undef gb_gfx_show
#undef spawn_fg
#undef waitpid
#undef gb_raw_open
#define gfx_area(what) ((what)==0?WIDTH*8u:(what)==1?HEIGHT*8u:(what)==2?WIDTH:HEIGHT)
#define gb_tiles(first,count,data) 0
#define gb_gfx_show(on) 0
#define gb_tile_row fake_row
#define gb_mouse_frame script_frame
#define spawn_fg fake_spawn
#define waitpid(pid) 0
#define gb_raw_open(path) (-1)
/* Text as itself, graphics tiles with bit 7 set, '?' = never drawn. */
static gfx_u8 grid[HEIGHT][WIDTH];
static gfx_u8 outside;
static const gfx_u8 *script;
static void fake_row(gfx_u8 r,gfx_u8 c,gfx_u8 n,const gfx_cell *s){
    gfx_u8 *g=&grid[r][c];
    if(r>=HEIGHT||c+n>WIDTH||n>20){outside=1;return;}
    for(;n;n--,s++)*g++=s->attr&GFX_TILE?s->tile|128:s->tile;
}
static int fake_spawn(const char *path,const char *arg){
    (void)arg;
    gb_puts(path);
    return -2;
}
static void show(gfx_u8 r){
    gfx_u8 c,t;
    const gfx_u8 *g=grid[r];
    for(c=0;c!=WIDTH;c++){
        t=*g++;
        gb_putc(t==' '?'-':t<128?t:t<130?'_':t==130?'@':'.');
    }
}
/* Undrawn cells, and cells beyond the 20x14 map that do not repeat it. */
static void check(void){
    gfx_u8 r,c,bad=0;
    const gfx_u8 *g=grid[0];
    for(r=0;r!=HEIGHT;r++)for(c=0;c!=WIDTH;c++,g++){
        if(*g=='?')bad=1;
        if(r>1&&r<HEIGHT-2){
            if(c>19&&*g!=g[-1])bad=2;
            if(r>15&&*g!=g[-WIDTH])bad=3;
        }
    }
    gb_putc('0'+bad);
}
/* Script pairs: a click at x,y; or y=255: print view x; or y=254: end. */
static int script_frame(void){
    gfx_u8 a,b;
    for(;;){
        a=*script++;b=*script++;
        if(b==254)return -1;
        if(b!=255)break;
        if(!a){show(0);show(1);show(HEIGHT-2);show(HEIGHT-1);check();}
        else show(a);
    }
    gb_mouse_x=a;gb_mouse_y=b;
    return GB_POINTER_PRIMARY;
}
'''

TAIL = r'''
static const gfx_u8 clicks[]={SCRIPT};
int main(void){
    unsigned int i;
    gfx_u8 *g=grid[0];
    for(i=0;i!=WIDTH*HEIGHT;i++)*g++='?';
    script=clicks;
    gb_putc('0'+desk_main());gb_putc('0'+outside);
    return 0;
}
'''

CURSES = r'''
#include "gbunix.h"
#undef gb_console_size
#undef gb_cell
static unsigned int size[3];
#define gb_console_size(what) size[what]
static int fake_cell(unsigned r,unsigned c,unsigned t){
    gb_putc('A'+r);gb_putc('A'+c);gb_putc(t);
    return 0;
}
#define gb_cell fake_cell
#include "curses.h"
static void num(int n){gb_putc(n<0?'-':'0'+n);}
static void run(unsigned w,unsigned h){
    size[0]=w;size[1]=h;
    num(move(h-1,w-1));num(addch('x'));num(addch('y'));
    num(move(h,0));num(move(0,w));num(move(-1,0));
}
int main(void){run(20,18);run(30,24);return 0;}
'''


def desk_source(w, h, script):
    text = (SDK / 'desk.c').read_text()
    art = (SDK / 'desk_art.h').read_text()
    small = re.sub(r'(patterns\[\]=\{)[^}]*', r'\g<1>0', art)
    assert small != art
    for old, new in (('#include "desk_art.h"', small), ('int main(void){', 'static int desk_main(void){')):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    tail = TAIL.replace('SCRIPT', ','.join('%d,%d' % p for p in script))
    return '#define WIDTH %du\n#define HEIGHT %du\n' % (w, h) + HEAD + text + tail


def line(w, *parts):
    """A wallpaper row of w cells with (column, text) drawn over it."""
    out = '.' * w
    for col, text in parts:
        out = out[:col] + text + out[col + len(text):]
    return out


def output(name, image):
    """Everything the program printed: command() alone returns seven rows."""
    c = CPU(import_file(CPU().boot().sram, name, image, 117)).boot()
    c.command(name)
    text = bytes(c.m[SCROLL:SCROLL + 640]).decode('ascii').rstrip(' ')
    assert len(text) < 640 and ' ' not in text, text
    return text


def bottom(w, text):
    return text.ljust(w - 3) + '1/1'


# Literal pixel positions per size. Tasks starts half a row above the lower
# panel; the X is the last two columns of the 16-wide card.
title, foot = 'About Desk     X', '        B Back  '
CASES = {
    (20, 18): dict(tasks=131, card=(3, 2), x=128, y=24,
                   head=line(20, (5, ' ' * 15), (2, title)), tail=line(20, (1, 'Notes'), (2, foot))),
    (26, 20): dict(tasks=147, card=(4, 5), x=152, y=32,
                   head=line(26, (5, title)), tail=line(26, (5, foot))),
}
assert len(title) == len(foot) == 16
with TemporaryDirectory() as td:
    for (w, h), c in CASES.items():
        r = c['card'][0]
        script = [(0, 255)]
        if w > 20:
            script += [(170, 4)]                         # right of System: nothing opens
        script += [(56, c['tasks']), (55, c['tasks'] + 1), (112, c['tasks'] + 1), (56, c['tasks'] + 1),
                   (h - 1, 255),                         # Launch failed beside the counter
                   (124, 4), (90, 36), (r, 255), (r + 6, 255),
                   (c['x'] - 1, c['y']), (r, 255),       # left of the X: stays open
                   (c['x'], c['y']), (r, 255), (h - 1, 255), (0, 254)]
        want = ''.join([
            '@Apps Places System '.ljust(w), '_' * w, '_' * w, bottom(w, ' Desk   Tasks'), '0',
            '/usr/bin/gbtop', bottom(w, 'Launch failed'),
            c['head'], c['tail'], c['head'],
            line(w), bottom(w, ' Desk   Tasks'), '10']).replace(' ', '-')
        name = 'gdesk%d' % w
        p = Path(td) / (name + '.c')
        p.write_text(desk_source(w, h, script))
        image = build(p, compiler)
        got = output(name, image)
        assert got == want, '%s\n got %s\nwant %s' % (name, got, want)
        print('PASS: Desk panels, wallpaper, hit boxes and About card at %dx%d' % (w, h), flush=True)
    p = Path(td) / 'gcurses.c'
    p.write_text(CURSES)
    image = build(p, compiler)
    got = output('gcurses', image)
    assert got == '0RTx0----' + '0X^x0----', got
    print('PASS: curses.h bounds follow gb_console_size at 20x18 and 30x24', flush=True)


def row(g, n):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[0, a:a + 20])


blank = CPU().boot().sram
for suffix in ('', '-32k'):
    with TemporaryDirectory() as td:
        rom = Path(td) / 'panels.gbc'
        rom.write_bytes((P / ('dist/gbunix-%s%s.gbc' % (VERSION, suffix))).read_bytes())
        data = bytearray(blank[:32768] if suffix else blank)
        if suffix:
            data[6] = 49
        assert not inspect(data)[2]
        Path(str(rom) + '.ram').write_bytes(data)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
            g.tick(30, False)
            for pid in (2, 3):
                type_command(g, 'topworker &')
                wait(g, lambda: shell_has(g, '%d started' % pid), 'worker %d' % pid)
                g.tick(30, False)
            type_command(g, 'desk')
            wait(g, lambda: g.memory[0xff40] & 8 and row(g, 0) == b'\x02Apps Places System ', 'Desk')
            g.tick(35, False)
            assert row(g, 17) == PANEL.encode(), row(g, 17)
            assert not g.memory[STACK_FAULT]
        finally:
            g.stop(save=False)
    print('PASS: lower panel shows page 1/1 with two jobs running', suffix or '128k', flush=True)
