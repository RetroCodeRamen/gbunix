# GB/UNIX Alpha 0.2.3 — experimental SM83 ABI v1

This is an original, fixed-address jump table, not FUZIX or POSIX binary compatibility. Each entry is a three-byte JP instruction; callers use CALL to the table address. The ABI is available to trusted ROM code after OS initialization. Dynamic loading of independently installed programs is not implemented in this version. All registers and flags are volatile unless a result is specified. Calls are synchronous, non-reentrant, and expect the OS memory map, SRAM enabled in bank 0, ROM bank 1 mapped at 0x4000, and a valid stack. No memory protection or pointer validation. Callers must provide valid buffers and NUL-terminated paths. The OS is not interrupt-safe. ABI version 1 is experimental and may change before stable release.

| Address | Name | Input | Result |
|---|---|---|---|
| 0x3000 | open | HL path | A descriptor (0–3), carry on error |
| 0x3003 | read | B fd, HL destination, C maximum bytes | A byte count, 0 at EOF |
| 0x3006 | write | B fd, HL source, C count | A bytes written |
| 0x3009 | close | B fd | A=0 |
| 0x300C | seek_end | B fd | A=0, offset set to EOF |
| 0x300F | truncate | B fd | A=0, file emptied and offset reset |
| 0x3012 | resolve | HL path | A VFS record index (255 = root; 0–23 SRAM; 24+ ROM), carry on error |
| 0x3015 | putc | A character | No defined return |
| 0x3018 | puts | HL NUL-terminated string | No defined return |
| 0x301B | create | HL path | A fd, opens existing or creates new regular file |
| 0x301E | mkdir | HL path | A=0 |
| 0x3021 | chdir | HL path | A=0 |
| 0x3024 | viewrender | none | Update visible output in screen buffer |
| 0x3027 | render | none | Copy screen buffer to hardware tile map |
| 0x302A | ir_sample | none | A=2 if light detected, A=0 otherwise; disables RP on return |
| 0x302D | ir_pulse | A=0 off, nonzero pulse | Emits bounded pulse (~80 us normal speed), LED off on return |

Except `resolve` and display routines, errors return A=255 and carry set; successful file operations clear carry. `resolve` only guarantees carry on failure (A unspecified); root is a successful A=255 with carry clear. The display routines have no status return. `putc`/`puts` append to the current command's 32-line output buffer. To refresh the physical screen, call viewrender and render.

Descriptors are 0–3, not Unix reserved stdin/stdout/stderr. `open` requires an existing regular file and opens at offset zero. SRAM handles are read/write; ROM handles are read-only. `create` rejects existing ROM files and creation inside read-only mounts. `create` opens without truncating. The descriptor pool is global, and each descriptor has its own offset. `read` never writes a trailing NUL; callers must append one if desired. `write` preserves the existing suffix on overwrite, extends up to 255 bytes, accepts all byte values including embedded NUL, and fails before writing when capacity would be exceeded. `read` uses an explicit length, not a terminator. ROM reads resolve validated active covers, while the underlying ROM path remains read-only. Activation, rollback, restore, history GC and changing factory mode invalidate open handles. Factory mode bypasses active covers. Invalid journal recovery blocks writes until explicit reset. No sparse files. A successful 255-byte read or write returns A=255 with carry clear; check carry to distinguish errors. ROM writes and truncation return A=255 with carry set. A handle whose offset is beyond EOF after another handle truncates the file returns an error on read/write; seek_end can recover it. Shell unlink invalidates all open descriptors. These are prototype semantics, not full POSIX semantics.

## Example SM83 assembly (illustrative, to link into trusted ROM code)

```asm
    ld hl, filename
    call $301B       ; create/open
    jr c, failed
    ld [handle], a
    ld b, a
    call $300F       ; truncate
    jr c, failed
    ld a, [handle]
    ld b, a
    ld hl, message
    ld c, 5
    call $3006       ; write five bytes
    jr c, failed
    ld a, [handle]
    ld b, a
    call $3009       ; close
    ret
failed:
    ; production code should close an opened handle on failure
    ret
filename: db "demo", 0
message: db "hello"
; handle must reside in writable RAM, not cartridge ROM
```

## Memory reservations

OS state, buffers and terminal output use 0xC000–0xC67F, 0xC700–0xC7FF, and 0xCA00–0xCB27 (banked-file cache and patch/IR state); stack starts at 0xD000 and grows downward. The instruction tests use 0xC800 and 0xC900 for temporary caller buffers. ROM file records occupy bank 1 starting at 0x4000. No region is yet formally assigned to dynamically loaded applications. The jump table is in fixed ROM bank 0, extension code begins at 0x3100; history code starts at 0x5000 in permanently mapped ROM bank 1; font data occupies 0x2000–0x2FFF. `symbols.txt` contains internal labels for debugging, not stable application entry points.

## Storage backend

MBC5 SRAM bank 0 contains metadata and a 240-byte allocation map at A610–A6FF, journal A700–A708, history A710 onward (three bytes per ROM record), remaining legacy extents reserved, and active/staged cover pointers at BF00–BFFF. Banks 1–15 expose 16 blocks of 512 bytes each. Block IDs 1–240 select bank `1+(id-1)//16` and offset `512*((id-1)%16)`. The header contains length, ROM owner ID (zero for ordinary files), additive payload check, additive base check; data starts at +4. One block per file or cover, maximum payload 255 bytes. File descriptor operations return with SRAM bank 0 restored. ROM code and records currently use banks 0 and 1, not all 512 ROM banks. IR calls are synchronous and use CGB normal speed; high-level transfer is shell-only in this alpha. No ABI changes to prior call addresses.

## v5 journal layout

A700: ROM record ID; A701–A705: desired active, staged, history 1–3 block IDs; A706: block to reclaim (0 means none); A707: additive checksum of A700–A706; A708: 0=empty, A5=committed/replayable, 5A=emergency reset in progress (factory-only). History pointer address = A710 + 3*(ROM record ID−24). Existing BF00 active/stage layout unchanged. No new ABI entry points; patch management is shell-only.
