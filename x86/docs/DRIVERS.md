# TanuX PC drivers

QEMU is not ThinkPad validation. Nothing here has run on the target
laptop, an IBM ThinkPad 380ED.

## Tiers

A device has a generic driver first. It uses only the standard PC
interface, so it should work on most machines. A driver for one chip may
be added later and must offer the same interface. The generic driver stays
as the fallback.

| Device | Generic driver | Chip driver |
|---|---|---|
| Text screen | VGA text 80×25 (`x86/kernel/vga.c`) | None |
| Graphics | VGA mode 12h (`x86/kernel/vga12.c`) | None. The ThinkPad's NeoMagic NM2160 is a later step |
| Keyboard | PS/2 (`x86/kernel/kbd.c`) | None |
| Mouse, TrackPoint | PS/2, three-byte packets (`x86/kernel/mouse.c`) | None |

## Graphics driver interface

`struct gfx_driver` in `x86/kernel/gfxdrv.h` is a surface with a width, a
height and 16 colours:

- `enter(rgb)` leaves text mode and loads the colours. The screen stays
  dark until `show()`, so half-drawn pictures are not seen.
- `leave()` returns to the text mode that was on before.
- `fill(color)` fills the surface.
- `cell(x, y, px, scale)` draws 8×8 pixels, each `scale` × `scale` screen
  pixels. `x` is a multiple of 8.

`x86/kernel/canvas.c` is the only user. It holds the Game Boy tiles, map
and palettes and centres the picture from the driver's width and height.
It has no VGA code. A new driver replaces the `drv` pointer there; no
probing exists yet.

## VGA mode 12h (`vga12.c`)

- 640×480, 16 colours, four planes, 60 Hz. The driver writes the standard
  register values itself; it makes no BIOS call.
- Before the switch it saves the text mode registers. `leave()` writes
  them back.
- The picture starts at offset `0x4000` of each plane and ends at
  `0xD5FF`. Text cells (planes 0 and 1) and the text font (plane 2) are
  below `0x2000`, so they survive.
- The canvas colours use DAC entries 16–31. Text uses 0–15.
- A Game Boy tile at scale 2 or 3 is exactly 2 or 3 bytes wide, so the
  driver writes whole bytes, one plane at a time.

Mode 13h (320×200) is too small for a 2× canvas. VESA 256-colour modes
are not needed: the five palettes that shared programs use fit 16 colours
([PLATFORM-DIFFERENCES.md](PLATFORM-DIFFERENCES.md), Graphics canvas).

## PS/2 mouse (`mouse.c`)

- `mouse_init` runs once at boot, before interrupts are on. It turns on the
  auxiliary port and IRQ12 in the 8042, then sends F6 (defaults), E8 03 (8
  counts per mm) and F4 (report movement). Without an answer it writes the
  old controller setting back, leaves IRQ12 masked, and the kernel prints
  `mouse: none found`.
- Keyboard and mouse share port `0x60`. Both interrupts use one handler,
  `kbd_on_irq`, which sorts bytes by status bit 5.
- Packets collect in a queue of 8 entries that grows only with button
  changes. `mouse_take` gives movement up to the next button change.
- `x86/kernel/event.c` turns this into the events of call 60, and
  `canvas.c` scales, clamps and draws the pointer.
- Not supported: wheels, serial and USB mice, a mouse plugged in after
  boot.

## Not known for the ThinkPad 380ED

- Whether the TrackPoint answers these commands, and how fast the pointer
  feels. `hwtest mouse` shows both.

- Whether the panel shows mode 12h at full size, centred or scaled.
- Whether the NM2160 needs registers beyond the standard ones when a
  program, not the BIOS, changes the mode. If the text screen does not come
  back, this is the first suspect.
- How fast a full redraw is.

`hwtest canvas` tests this on the machine.
