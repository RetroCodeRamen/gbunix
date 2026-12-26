"""C-022e / C-051b: GBUI places its rows and columns from gfx_area.

Static part: GB_TEXT_LINE_MAX has one definition in c_sdk (gblimits.h), and
both Game Boy headers that offer it include that file.

Instruction harness, real SDCC build of the unchanged lib/*.c files. Only
gfx_area, the tile calls and the pointer are replaced, so the drawing goes
into a grid that can be larger than the LCD. gfx_area is not constant here,
as on the PC. At 20x18 and at 30x24 cells the test reads back: labels up to
the last cell and refusals past it, the title and the Close edges, the
dialog (one and two buttons, clicks outside ignored), ui_notice, menu
bounds, text wrap, cursor Down, and the character picker.

PyBoy, both SRAM profiles: guidemo keeps its exact Game Boy layout: Close
starts at x=112 on row 0, and OK covers x 48..111 on row 10."""
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from kernel.state import TERMINAL_PID, STACK_FAULT
from tests.test import CPU, P
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect
from tools.version import VERSION

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'

SDK = P / 'c_sdk'
defined = [p.relative_to(SDK).as_posix() for p in sorted(SDK.rglob('*.[ch]'))
           if re.search(r'^\s*#\s*define\s+GB_TEXT_LINE_MAX\b', p.read_text(), re.M)]
assert defined == ['sdcc/gblimits.h'], defined
assert '#include "gblimits.h"' in (SDK / 'sdcc/gbunix.h').read_text()
assert '#include "../sdcc/gblimits.h"' in (SDK / 'include/unistd.h').read_text()
print('PASS: GB_TEXT_LINE_MAX is defined once, in sdcc/gblimits.h', flush=True)

# Shared by the three programs: the replaced platform calls and the result printer.
COMMON = r'''
#include "gbui.h"
#undef gfx_area
#undef gb_tile_row
#undef gb_tiles
static unsigned int area[4];
#define gfx_area(what) area[what]
#define gb_tile_row fake_row
#define gb_tiles(first,count,data) 0
static gfx_u8 grid[24][32];
static gfx_u8 outside;
static int fake_row(unsigned r,unsigned c,unsigned n,const gfx_cell *s){
    if(r>=area[3]||c+n>area[2]){outside=1;return -1;}
    while(n--)grid[r][c++]=(s++)->tile;
    return 0;
}
static void size(gfx_u8 w,gfx_u8 h){
    gfx_u8 r,c;
    area[0]=(unsigned)w<<3;area[1]=(unsigned)h<<3;area[2]=w;area[3]=h;
    for(r=0;r!=24;r++)for(c=0;c!=32;c++)grid[r][c]='.';
}
/* Row and column of a character, as two letters (A = 0). */
static void where(gfx_u8 ch){
    gfx_u8 r,c;
    for(r=0;r!=24;r++)for(c=0;c!=32;c++)if(grid[r][c]==ch){gb_putc('A'+r);gb_putc('A'+c);return;}
    gb_putc('?');
}
static void num(int n){gb_putc(n<0?'-':'0'+n);}
'''

CONTROLS = COMMON + r'''
gfx_u8 ui_x,ui_y;
static const gfx_u8 *script;
static gfx_u8 polls;
int ui_start(void){return 0;}
void ui_end(void){}
gfx_u8 ui_hit(gfx_u8 row,gfx_u8 col,gfx_u8 width,gfx_u8 height){
    return (gfx_u8)(ui_x-col)<width && (gfx_u8)(ui_y-row)<height;
}
/* One primary click per script pair (row, column); 255 ends the input. */
int ui_poll(void){
    if(*script==255)return -1;
    ui_y=*script++;ui_x=*script++;polls++;
    return GB_POINTER_PRIMARY;
}
#include "lib/ui_controls.c"
#undef COLS
#undef ROWS
#include "lib/gbui_window.c"
#ifdef DIALOGS
#include "lib/gbui_dialog.c"
#undef ROW
#undef COL
#include "lib/ui_notice.c"
SCRIPTS
static void run(gfx_u8 w,gfx_u8 h,const gfx_u8 *s){
    size(w,h);
    script=s;polls=0;
    num(gbui_dialog("T","M","Y","N"));num(polls);
    where('T');where('M');where('Y');where('N');
    num(gbui_dialog("T","M","Y","N"));num(polls);
    size(w,h);
    num(gbui_dialog("T","M","Y",0));num(polls);where('Y');
    size(w,h);
    num(ui_notice("t","M"));num(polls);where('N');where('M');where('O');
    num(outside);
}
#else
#include "lib/gbui_menu.c"
#define small 0
#define large 0
static gbui_item item={0,0,6,7,1,"i"};
static gfx_u8 at(gfx_u8 y,gfx_u8 x){ui_y=y;ui_x=x;return gbui_close(GB_POINTER_PRIMARY);}
static gfx_u8 fires(gfx_u8 row,gfx_u8 col){
    item.row=ui_y=row;item.col=ui_x=col;
    return gbui_action(&item,1,GB_POINTER_PRIMARY);
}
static void run(gfx_u8 w,gfx_u8 h,const gfx_u8 *s){
    script=s;
    size(w,h);
    num(ui_label(h-1,0,w,"abcdefghijklmnopqrstuvwxyz0123",0));
    gb_putc(grid[h-1][0]);gb_putc(grid[h-1][w-1]);
    num(ui_label(h,0,1,"",0));num(ui_label(0,w,1,"",0));num(ui_label(0,1,w,"",0));
    size(w,h);
    num(gbui_window("T"));where('T');where('C');
    num(at(0,w-6));num(at(0,w-1));num(at(0,w-7));num(at(1,w-6));
    num(fires(h-1,w-6));num(fires(h,0));num(fires(0,w-5));
    num(outside);
}
#endif
int main(void){
    run(20,18,small);gb_putc('/');run(30,24,large);
    return 0;
}
'''

TEXT = COMMON + r'''
#include "lib/ui_controls.c"
#undef COLS
#undef ROWS
#include "lib/gbui_text.c"
#define cell picker_cell
#include "lib/gbui_picker.c"
static char wrap[]="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij";
static char lines[]="A\nB";
static void run(gfx_u8 w,gfx_u8 h){
    size(w,h);
    T.buf=wrap;T.len=T.max=36;T.pos=T.top=0;T.row=1;T.rows=h-5;
    num(gbui_text_draw());
    gb_putc(grid[1][0]&127);gb_putc(grid[1][w-1]);gb_putc(grid[2][0]);
    num(gbui_text_key(GB_DOWN));gb_putc(wrap[T.pos]);
    size(w,h);
    T.buf=lines;T.len=T.max=3;T.pos=3;
    num(gbui_text_draw());where('A');where('B');
    size(w,h);
    K.row=h-3;
    num(gbui_picker_draw());where('a');where('t');where('u');where('N');where(GBUI_ENTER_TILE);
    num(outside);
}
int main(void){
    run(20,18);gb_putc('/');run(30,24);
    return 0;
}
'''


def cells(*pairs):
    return ''.join(chr(65 + r) + chr(65 + c) for r, c in pairs)


# Clicks (row, column): dialog outside and beside the accept button, then
# accept; then cancel; then a one-button dialog beside and on OK; notice OK.
def script(name, row, col):
    clicks = [(0, 0), (row + 5, col), (row + 5, col + 1),
              (row + 5, col + 9),
              (row + 5, col + 4), (row + 5, col + 13), (row + 5, col + 5),
              (row + 5, col + 12)]
    return 'static const gfx_u8 %s[]={%s,255};' % (name, ','.join('%d,%d' % c for c in clicks))


def window(last, close):
    return ''.join(['0a', last, '---', '0', cells((0, 0), (0, close + 1)), '1100', '700', '0'])


def dialogs(row, col):
    return ''.join([
        '03', cells((row, col), (row + 2, col), (row + 5, col + 1), (row + 5, col + 9)),
        '14',
        '07', cells((row + 5, col + 5)),
        '08', cells((row, col + 1), (row + 2, col), (row + 5, col + 8)),
        '0'])


def text(edge, wrapped, row, left):
    return ''.join([
        '0A', edge, wrapped, '1', wrapped,
        '0', cells((1, 0), (2, 0)),
        '0', cells((row, left), (row, left + 19), (row + 1, left), (row + 1, left + 19), (row + 2, left + 19)),
        '0'])


# Literal positions: the Game Boy's (C-022e), and a 30x24 cell area.
source = CONTROLS.replace('SCRIPTS', script('small', 5, 1) + '\n' + script('large', 8, 6))
expected = {
    'gwindow': window('t', 14) + '/' + window('3', 24),
    'gdialog': dialogs(5, 1) + '/' + dialogs(8, 6),
    'gtext': text('T', 'U', 15, 0) + '/' + text('d', 'e', 21, 5),
}
with TemporaryDirectory() as td:
    images = {}
    for name, body in (('gwindow', source), ('gdialog', '#define DIALOGS\n' + source), ('gtext', TEXT)):
        p = Path(td) / (name + '.c')
        p.write_text(body)
        images[name] = build(p, compiler)
for name, image in images.items():
    got = CPU(import_file(CPU().boot().sram, name, image, 117)).boot().command(name).replace('\n', '')
    assert got == expected[name], '%s\n got %s\nwant %s' % (name, got, expected[name])
print('PASS: GBUI geometry follows gfx_area at 20x18 and 30x24', flush=True)


def row(g, n):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[0, a:a + 20])


def xy(g):
    return g.memory[0xfe01] - 8, g.memory[0xfe00] - 16


def click(g, x, y):
    for axis, value in enumerate((x, y)):
        for _ in range(36):
            d = value - xy(g)[axis]
            if not d:
                break
            n = min(abs(d), 8)
            g.button(('left', 'right', 'up', 'down')[axis * 2 + (d > 0)], n)
            g.tick(n + 4, False)
        assert xy(g)[axis] == value, (xy(g), x, y)
    tap(g, 'a')
    g.tick(35, False)


def demo(g):
    return g.memory[TERMINAL_PID] == 2 and g.memory[0xff40] & 8 and row(g, 0) == b' GBUI Demo     Close'


blank = CPU().boot().sram
for suffix in ('', '-32k'):
    with TemporaryDirectory() as td:
        rom = Path(td) / 'gbuiarea.gbc'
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
            type_command(g, 'guidemo')
            wait(g, lambda: demo(g), 'guidemo')
            g.tick(35, False)
            for x in (48, 111):
                click(g, 70, 12)                     # About
                assert row(g, 5)[1:6] == b' GBUI' and b'Toolkit example' in row(g, 7), (row(g, 5), row(g, 7))
                assert row(g, 10)[6:14] == b'   OK   ', row(g, 10)
                for outside in (47, 112):
                    click(g, outside, 84)
                    assert b'Toolkit example' in row(g, 7), ('dialog closed at', outside)
                click(g, x, 84)
                assert demo(g) and b'Toolkit example' not in row(g, 7), ('dialog open at', x)
            click(g, 111, 4)
            assert demo(g), 'window closed left of Close'
            click(g, 112, 4)
            wait(g, lambda: g.memory[TERMINAL_PID] == 1 and b'G-Shell' in tiles(g), 'G-Shell')
            assert not g.memory[STACK_FAULT]
        finally:
            g.stop(save=False)
    print('PASS: guidemo title, Close and dialog edges unchanged', suffix or '128k', flush=True)
