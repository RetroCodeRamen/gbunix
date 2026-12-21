"""TanuX boot splash: fixed-ROM routine, art in the banked boot-font bank.

Called once from boot after boot_guard, with the LCD off, interrupts
disabled (IE=0), VBK 0, ROM bank 1 mapped and the 9800h attribute map clear.
Nothing has been launched and the startup marker is not armed, so power-off
at the splash is an ordinary power-off.

Skipped, exactly as before the splash existed, when SAFE is already set
(Start+Select, invalid journal, reset or interrupted-start marker) or B is
held for one-boot recovery: emergency and recovery selection never wait for A.

Otherwise: copy tiles to 9000h (signed tile data, LCDC bit 4 clear, so the
font at 8000h-8FFFh is untouched), the map to 9800h and BG palette 0; turn on
the LCD; wait for A to be released (a held power-on A does not count), then a
fresh press, then SETTLE consecutive released frames, so neither the press
nor a contact bounce reaches the shell. Switch the LCD off inside VBlank,
zero every VRAM byte the splash wrote and restore shell palette 0. VRAM and
palette state then match the no-splash boot exactly; the caller continues
the unchanged boot (render, LCD on, init_start samples the joypad into PREV).
"""
from kernel.splash_art import TILE_BYTES, MAP_BYTES, SHELL_PALETTE0
from kernel.color import PALETTES

# A must stay released for this many sampled frames (~50 ms) after the press.
SETTLE = 3
A_BUTTON = 0x10  # joy: buttons in the high nibble (A, B, Select, Start)
B_BUTTON = 0x20


def build_splash(g):
    globals().update(g)
    m = FACTORY_MANIFEST
    bank = m['splash_offset'] // 16384
    assert bank == m['font_offset'] // 16384 and 1 < bank < 256
    src = 0x4000 + m['splash_offset'] % 16384
    assert src + m['splash_bytes'] <= 0x8000
    assert m['splash_bytes'] == TILE_BYTES + MAP_BYTES + 16
    assert tuple(PALETTES[0]) == SHELL_PALETTE0
    label('splash')
    get(SAFE); emit(0xb7, 0xc0)                  # or a; ret nz
    call('joy'); emit(0xe6, B_BUTTON, 0xc0)      # and B; ret nz
    ld(bank); put(0x2000)
    hl(src); de(0x9000); bc(TILE_BYTES); call('splash_copy')
    de(0x9800); bc(MAP_BYTES); call('splash_copy')
    call('splash_palette')
    ld(1); put(0x2000)
    ld(0x81); ldhput(0x40)                       # LCD on, BG on, tiles 8800h signed
    label('splash_release'); call('joy'); emit(0xe6, A_BUTTON); jnz('splash_release')
    label('splash_press'); call('joy'); emit(0xe6, A_BUTTON); jz('splash_press')
    label('splash_settle'); emit(0x0e, SETTLE)
    label('splash_frame'); call('joy'); emit(0xe6, A_BUTTON); jnz('splash_settle')
    label('splash_vblank'); ldhget(0x44); cp(144); jnz('splash_vblank')
    label('splash_line'); ldhget(0x44); cp(144); jz('splash_line')
    emit(0x0d); jnz('splash_frame')
    label('splash_done'); zero(); ldhput(0x40)   # LY=145: still VBlank
    de(0x9000); bc(TILE_BYTES); call('splash_zero')
    de(0x9800); bc(MAP_BYTES); call('splash_zero')
    ld(bank); put(0x2000)
    hl(src + TILE_BYTES + MAP_BYTES + 8); call('splash_palette')
    ld(1); put(0x2000); label('splash_exit'); ret()
    # HL (banked ROM) -> DE, BC bytes, BC > 0.
    label('splash_copy'); emit(0x2a, 0x12, 0x13, 0x0b, 0x78, 0xb1); jnz('splash_copy'); ret()
    label('splash_zero'); zero(); emit(0x12, 0x13, 0x0b, 0x78, 0xb1); jnz('splash_zero'); ret()
    # Eight bytes at HL -> BG palette 0 (LCD off).
    label('splash_palette'); ld(0x80); ldhput(0x68); emit(0x06, 8)
    label('splash_pal_loop'); emit(0x2a); ldhput(0x69); emit(0x05); jnz('splash_pal_loop'); ret()
