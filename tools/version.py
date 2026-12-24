"""One source for the public version (contract C-027f P6).

The number lives in the top-level VERSION file: the last tag plus `+dev`
during development, the bare release number on the tagged commit. The GBC
build, its output names and every test read it from here, so a bump touches
no test.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION').read_text().strip()
BANNER = 'TanuX ' + VERSION          # /boot/version, ROM banner, `ver` line 1
BANNER_B = BANNER.encode()
STEM = 'gbunix-' + VERSION           # build-output prefix in dist/
ROM = STEM + '.gbc'
ROM32 = STEM + '-32k.gbc'
DEMO = STEM + '-demo.sav'
FULL = STEM + '-full.sav'
