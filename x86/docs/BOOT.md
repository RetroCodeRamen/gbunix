# GB/UNIX PC boot path

This is the P1 BIOS boot sequence used by the current `x86/` image. It is a
QEMU i386 floppy image. It is not a UEFI loader and it is not a claim that
the IBM ThinkPad 380ED has been booted.

## Image layout

| Offset | Contents |
|---|---|
| LBA 0, bytes 0–511 | 16-bit BIOS boot sector with FAT12 BPB and `55 AA` |
| LBA 1 onward | Flat 32-bit kernel binary, loaded at physical `0x00010000` |

The image file is a 1.44 MiB raw floppy (`512 * 2880` bytes) built only
under `x86/build/`. The loader currently reads a fixed 64-sector window
(32 KiB) starting at LBA 1. The Makefile rejects a kernel binary larger
than that window.

## Real-mode stage

BIOS loads the first sector to `0x7C00` and jumps there with the boot
drive in `DL`. The boot sector:

1. Sets real-mode `DS/SS/SP`.
2. Prints `GB/UNIX PC boot` with BIOS teletype.
3. Reads kernel sectors one at a time with INT 13h AH=02h, converting LBA
   to CHS for 18 sectors/track and 2 heads. Failed reads reset the drive
   and retry twice.
4. Enables A20 with port `0x92`, then the keyboard-controller method as a
   fallback for older chipsets.
5. Loads a three-entry GDT and sets `CR0.PE`.
6. Far-jumps to 32-bit code, loads flat data selectors, sets a temporary
   stack at `0x00090000`, and jumps to `0x00010000`.

## Protected-mode kernel entry

`kernel/entry.S` reloads its own GDT, installs selectors `0x08` (code) and
`0x10` (data), sets the linker-provided stack, clears BSS, and calls
`kernel_main`. Interrupts stay disabled. There is no IDT in this slice.

## Reproduce

From the repository root of this worktree:

```sh
make -C x86
make -C x86 test
```

Interactive QEMU, when a display is wanted:

```sh
qemu-system-i386 -machine pc -cpu pentium -m 32 \
  -drive file=x86/build/gbunix.img,format=raw,if=floppy -boot a \
  -serial stdio
```

The smoke test is headless: `-display none`, serial captured to
`x86/build/serial.log`. Success requires the deterministic serial
transcript, including a VGA row-0 readback and `SMOKE:OK`.

## Limits

- QEMU is the only validated machine for this checkpoint.
- No physical floppy, hard disk, or ThinkPad write is performed.
- Keyboard, PIC, PIT, paging, and a physical page allocator are later P1/P2
  work.
- The ThinkPad 380ED remains the eventual hardware target; QEMU success is
  not physical validation.
