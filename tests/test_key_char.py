"""Keyboard character call (contract C-042, C-022d), instruction harness.

A real SDCC GBX5 client, run from the ROM prompt on the real kernel:
1. gb_key_char() is the Game Boy stub: -1 (GB_KEY_NONE) on every call,
   because no keyboard exists until the dock.
2. gbui_text_type applies keyboard results to the GBUI text area:
   printable inserts, GB_KEY_ENTER inserts LF, GB_KEY_BACKSPACE deletes
   before the cursor; Tab, DEL, control codes, a full buffer and
   Backspace at position 0 are refused (-1) and change nothing.
Unchanged button behaviour with no keyboard is covered by the existing
Notes, editor, GBUI and input suites."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU
from tools.save_tool import import_file
from c_sdk.sdcc_build import build

SOURCE = r'''
#include <stdio.h>
#include "gbui.h"
static char b[8], out[24];
static const int seq[] = {'h', 'i', GB_KEY_BACKSPACE, GB_KEY_ENTER, 9, 127, 31, 'x', 'y', 'z'};
int main(void){
    unsigned char i, n = 0;
    int a = gb_key_char(), c = gb_key_char();
    if (a != -1 || c != GB_KEY_NONE) return 1;
    out[n++] = '-'; out[n++] = '1'; out[n++] = ' ';
    gbui_text_area.buf = b; gbui_text_area.max = 4;
    for (i = 0; i != sizeof seq / sizeof seq[0]; i++)
        out[n++] = gbui_text_type(seq[i]) ? 'r' : '.';
    gbui_text_area.pos = 0;
    out[n++] = gbui_text_type(GB_KEY_BACKSPACE) ? 'r' : '.';
    out[n] = 0;
    puts(out);
    for (i = 0; i != gbui_text_area.len; i++) out[i] = b[i] == '\n' ? '|' : b[i];
    out[i] = 0;
    puts(out);
    return 0;
}
'''

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
with TemporaryDirectory() as td:
    p = Path(td) / 'keychar.c'
    p.write_text(SOURCE)
    image = build(p, compiler)
s = import_file(CPU().boot().sram, 'keychar', image, 117)
got = CPU(s).boot().command('keychar')
# h i BS Enter: ok; Tab DEL 31: refused; x y: ok; z: full; BS at 0: refused.
assert got == '-1 ....rrr..rr\nh|xy', repr(got)
print('PASS: gb_key_char stub returns -1 (no keyboard); gbui_text_type inserts, '
      'Enter = LF, Backspace deletes, refuses Tab/DEL/control/full/start.')
