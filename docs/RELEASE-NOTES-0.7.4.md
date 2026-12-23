# TanuX v0.7.4 — One OS. Many Machines.

GB/UNIX has outgrown its original name. This is the first public alpha under the TanuX identity, still a native Game Boy Color operating system, now joined by an experimental independently bootable i386 PC foundation.

<img src="https://raw.githubusercontent.com/RetroCodeRamen/tanux/v0.7.4/docs/screenshots/tanux/splash.png" alt="Actual TanuX Game Boy Color startup screen" width="480">

*Actual 160 × 144 Game Boy Color startup frame captured in PyBoy. Press and release A to continue to G-Shell; recovery chords bypass it.*

## Game Boy Color

- Copper-leaf TanuX boot screen, with fresh-press gating and recovery paths preserved.
- Native GBUI toolkit, desktop Files, graphical file operations and editor round trip, with a visible failure notice when edits cannot be saved.
- V11 execution foundations: nine logical descriptors, segmented executables, bounded application preemption, pinned stack contexts, SRAM backing and process accounting.
- ABI 6 extended services and M4b user-space supervision: generation-checked signals, G-Shell kill/jobs and GBTop signal state.
- 64 factory native executables, independently built and included in ROM.

## Experimental PC image (P2a)

- Native 32-bit i386 BIOS boot from a 1.44 MB floppy image; protected-mode kernel, IRQ/PIT/keyboard, VGA and serial console, BIOS E820 map and checked physical page allocator.
- Supervisor paging and an interactive shell: help, echo, clear, mem, uptime, version.
- QEMU tested at 16, 32 and 64 MiB. No physical ThinkPad test, disk installation, filesystem or graphical PC desktop is claimed. The later P2b/P2c work is not included.

## Qualification

- Original full GBC run: 123/124 modules passed. The sole failure was an early A press in the cover-recovery test; the corrected test passed all eight scenarios on both SRAM profiles without changing the ROM. Passing evidence for all 124 modules.
- Independent rebuild: all 64 factory executables rebuilt; 71 compared GBC files byte-identical; PC floppy image also byte-identical and clean QEMU suite passed.
- [Full qualification and SHA-256 evidence](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4/docs/QUALIFICATION-0.7.4.md).

Physical GBC and ThinkPad hardware validation remains pending. This is an alpha: use matching ROM and GBX components, back up existing saves, and start with a fresh disposable save. Historical filenames and technical identifiers have been preserved. The x86 image is for emulators or removable floppy media only; do not install it to a physical hard drive.

## Downloads

Choose the standard 128 KiB or 32 KiB Game Boy Color ROM according to cartridge SRAM geometry. The hardware kit supplies isolated test pairs, not evidence of physical testing. The PC image is `tanux-pc-p2a-0.7.4.img`. Verify the release assets using the included SHA-256 manifest.
