#!/usr/bin/env python3
"""TanuX boot splash on the PyBoy CGB, both cartridge save profiles.

Real joypad: indefinite wait without A, held A at power-on, fresh press and
release, normal G-Shell boot with no ghost input, recovery chords that skip
the splash, and a cold reboot of the saved cartridge. Captures the actual
LCD frame to docs/screenshots/tanux/splash.png (128 KiB profile).
Run after python3 build.py; set OPENBLAS_NUM_THREADS=1 where threads are tight.
"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles, wait, splash_visible, press_start, boot_recovery, png_chunk
from kernel.splash_art import TILES, MAP, IMAGE, PALETTE, SHELL_PALETTE0, TILE_BYTES
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
INIT_REASON, INIT_READY = 0xc9da, 0xc9de
sym = {n: int(a, 16) for a, n in (l.split() for l in (ROOT / 'dist' / 'symbols.txt').read_text().splitlines())}
SHOT = ROOT / 'docs' / 'screenshots' / 'tanux'


def open_game(f):
    g = PyBoy(str(f), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    return g


def bg_palette0(g):
    old = g.memory[0xff68]
    out = []
    for i in range(8):
        g.memory[0xff68] = i
        out.append(g.memory[0xff69])
    g.memory[0xff68] = old
    return tuple(out[i] | out[i + 1] << 8 for i in (0, 2, 4, 6))


def reach_splash(g):
    frames = 0
    while not splash_visible(g):
        g.tick(1, False); frames += 1
        assert frames < 600, 'no TanuX splash: ' + repr(tiles(g))
    return frames


def check_splash(g):
    assert splash_visible(g)
    assert bytes(g.memory[0, 0x9000:0x9000 + TILE_BYTES]) == TILES
    assert bytes(g.memory[0, 0x9800:0x9800 + 576]) == MAP
    assert bytes(g.memory[1, 0x9800:0x9c00]) == bytes(1024), 'attributes must stay palette 0, bank 0'
    assert bg_palette0(g) == PALETTE, bg_palette0(g)
    assert g.memory[INIT_READY] == 0 and g.memory[INIT_REASON] == 0
    pc = g.register_file.PC
    assert sym['splash'] <= pc < sym['splash_copy'] or sym['joy'] <= pc < sym['joy'] + 40, hex(pc)


def frame(g):
    g.tick(1, True); g.tick(1, True)
    return g.screen.ndarray[:, :, :3].copy()


def check_frame(rgb):
    # Every pixel's colour is a fixed function of the composed palette index.
    seen = {}
    for y in range(144):
        for x in range(160):
            c = tuple(int(v) for v in rgb[y, x])
            assert seen.setdefault(IMAGE[y][x], c) == c, (x, y)
    assert len(set(seen.values())) == 4, seen


def shell_ready(g):
    wait(g, lambda: g.memory[INIT_READY] == 1 and g.memory[INIT_REASON] == 2 and tiles(g).startswith(b'G-Shell'), 'G-Shell ready', splash=False)


def no_ghost(g):
    # Command line empty, keyboard cursor and page at their initial values.
    assert g.memory[0xc000] == 0 and g.memory[0xc020] == 0, bytes(g.memory[0xc000:0xc030])
    assert g.memory[0xc001] == 0 and g.memory[0xc002] == 0
    g.tick(120, False)
    assert g.memory[0xc000] == 0 and g.memory[0xc020] == 0


def save_png(rgb, path):
    raw = b''.join(b'\0' + r.tobytes() for r in rgb)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', struct.pack('>IIBBBBB', 160, 144, 8, 2, 0, 0, 0))
                     + png_chunk(b'IDAT', zlib.compress(raw, 9)) + png_chunk(b'IEND', b''))


results = {}
with TemporaryDirectory() as td:
    for profile in ('', '-32k'):
        label = profile or '128k'
        f = Path(td) / ('cart' + profile + '.gbc')
        shutil.copyfile(ROOT / 'dist' / ('gbunix-'+_TV + profile + '.gbc'), f)
        r = results[label] = {}
        # 1. Blank save: splash, no A for ten seconds, then press and release.
        g = open_game(f)
        try:
            r['frames_to_splash'] = reach_splash(g)
            g.tick(3, False); check_splash(g)
            rgb = frame(g); check_frame(rgb)
            if not profile:
                SHOT.mkdir(parents=True, exist_ok=True)
                save_png(rgb, SHOT / 'splash.png')
            g.tick(600, False); check_splash(g)
            # Holding A does not continue; the release does.
            g.button_press('a'); g.tick(90, False); check_splash(g)
            g.button_release('a')
            n = 0
            while splash_visible(g):
                g.tick(1, False); n += 1
                assert n < 30
            r['release_to_lcd_off_frames'] = n
            m = 0
            while not (g.memory[INIT_READY] == 1 and tiles(g).startswith(b'G-Shell')):
                g.tick(1, False); m += 1
                assert m < 1800, tiles(g)
                assert not splash_visible(g), 'splash shown twice'
            r['release_to_shell_ready_frames'] = n + m
            shell_ready(g)
            assert bg_palette0(g) == SHELL_PALETTE0
            assert bytes(g.memory[0, 0x9000:0x9000 + TILE_BYTES]) == bytes(TILE_BYTES)
            no_ghost(g)
        finally:
            g.stop(save=True)
        # 2. Cold boot of the saved cartridge with A held from power-on.
        g = open_game(f)
        try:
            g.button_press('a')
            reach_splash(g); g.tick(120, False); check_splash(g)
            g.button_release('a'); g.tick(120, False); check_splash(g)
            press_start(g)
            shell_ready(g); no_ghost(g)
        finally:
            g.stop(save=True)
        # 3. Bounce: a two-frame release, then A again, still at the splash.
        g = open_game(f)
        try:
            reach_splash(g)
            g.button_press('a'); g.tick(10, False)
            g.button_release('a'); g.tick(1, False)
            g.button_press('a'); g.tick(30, False); check_splash(g)
            g.button_release('a')
            shell_ready(g); no_ghost(g)
        finally:
            g.stop(save=True)
        # 4. Recovery chords never show the splash.
        g = open_game(f)
        try:
            boot_recovery(g)
            assert g.memory[INIT_REASON] == 3
        finally:
            g.stop(save=False)
        g = open_game(f)
        try:
            g.button_press('start'); g.button_press('select')
            seen = False
            for _ in range(360):
                g.tick(5, False)
                seen |= splash_visible(g)
                if g.memory[INIT_REASON] == 8 and tiles(g).startswith(b'Recovery'):
                    break
            else:
                raise AssertionError('factory recovery chord: ' + repr(tiles(g)))
            assert not seen, 'splash shown with Start+Select held'
        finally:
            g.stop(save=False)
        print('PASS: PyBoy', label, 'splash art/palette, indefinite wait, held A, fresh press, bounce, shell boot without ghost input, recovery chords skip', flush=True)
print(json.dumps(results, indent=1))
