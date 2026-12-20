# Atomic editor saves and SRAM recovery · 0.6.5.8.2.6

For current ordinary chained writes, allocation/link transactions and cover stage/discard, see the [0.7.2.4 block-durability report](BLOCK-DURABILITY.md). The bounded replacement design and measurements below describe the original release.

## What changed

The earlier editor opened its destination with O_TRUNC before writing the new bytes. In the instruction harness, 9 of 12 SRAM write boundaries on an edit of a five-byte file left invalid or intermediate contents. The corresponding counts were 63/66 for a 47-byte file, 110/115 for a 100-byte file and 14/17 for a newly created file. A reset could leave a zero-length file with an old checksum or a partially initialized directory entry. A capacity check alone could not prevent that.

A separate boot failure was reproducible before any application ran. The bank probe wrote 0x51 at raw offset 0x200F over the eleventh payload byte of block one. A reset before restoration left a bad checksum at the following boot. Boot, diagsram and storcheck originally moved to BDFF and BFFF. In 0.7.4 the 64th factory executable would collide with BFFF. Route flag indices 127 onward to a reserved spill area at BDD6..BDFE instead, preserving both probes at byte 511 and keeping every previous flag address. Both are reserved in metadata bank zero and land on the final reserved byte of a data block in other banks. Diagnostics still require disposable test saves.

The original A5 publication journal checksummed its four control fields. A damaged temporary file could be copied over a good destination during replay. The kernel now validates the entire temporary file again before copying, including after a partial replay has cleared its name. A bad source leaves the pending marker and enters write-blocked recovery.

## Application interface

SDCC unistd.h exposes a new five-word call at 30F9.

```c
int gb_replace_if(const char *path, const void *data, unsigned int len,
                  const void *expected, unsigned int expected_len);
```

Use gb_replace(path,data,len) for unconditional creation or replacement. The macro passes GB_ANY (FFFE). GB_ABSENT (FFFF) requires a missing final component. An expected length of 0–224 compares the complete old length and every byte. A matching empty file is distinct from an absent file. Callers supply valid WRAM buffers and a NUL-terminated path. The call returns zero on success, -2 for block exhaustion, -3 for a comparison conflict and -1 for other failures, including a missing parent, exhausted directory, invalid length or corrupt existing chain. The operation works from a cooperative group. It holds no lock across user input. A descriptor opened on the same record keeps its offset, which may now be past EOF.

The editor retains the original 200-byte text limit and keeps a second copy inside its own bank. A concurrent creation or a different file body causes a conflict at save. It reports File changed and exits, losing unsaved edits. Identical contents are accepted even if a file was removed and recreated. Programs should reopen after a conflict.

## Commit protocol

The on-disk format remains GBUFS 10. Only live journal interpretation has changed. The new format fits within unused bank-zero bytes and costs no directory entry, dedicated data block or additional fixed WRAM. A clean save remains readable. Use this kernel to recover an interrupted A6 operation before switching versions.

| Bank-zero address | Meaning |
|---|---|
| BE05 | Shared marker. 00 idle, A5 legacy publication, A6 replacement |
| BE06 | Destination record ID |
| BE07 | Parent ID |
| BE08 | New head, or zero for inline |
| BE09 | First obsolete block to release, or zero |
| BE0A | Payload length 0–224 |
| BE0B–BE16 | NUL-terminated name, zero padded |
| BE17–BEF6 | Up to 224 bytes of data |
| BEF7–BEF8 | Two running checksum bytes |

Starting with x=y=0, update x=(x+byte) mod 256 and y=(y+x) mod 256 over BE06–BE16 and exactly the indicated data length. Store x followed by y. Unused journal payload is ignored. This detects common accidental damage and provides no protection against deliberate manipulation.

1. Resolve the path and validate the complete old chain or inline checksum. Compare expected data when requested. For creation, find a free record without changing it. For promotion, find a free block without marking it.
2. Write the body and checksums. A single A6 marker commits the transaction. Before it, the old file or absence remains visible and no new allocation needs rollback.
3. Validate and replay the journal. For 48–224 bytes use an available block, reusing the old head where possible. Rewrite its end link, checksum, length and contents. For 0–47 bytes write inline. Set the record name, head, parent and type from the journal.
4. Release the old tail, or the complete old chain after demotion. Reclamation only clears allocation flags and leaves links available for another replay. Clear the marker last.

Boot uses the same replay code. Repeated resets can interrupt any of steps 3–4. No other kernel writer or process runs during the call. The timer ISR stays fixed, does no filesystem work and uses the existing six-byte frame. Bank 15 provides bounded preparation and replay. Its fixed SRAM helper restores metadata bank zero. Chain traversal and deallocation execute with bank 1 mapped.

## Scope

The guarantee assumes a valid starting volume, stable cartridge geometry, ordered completed byte writes and a successful subsequent mount. An interruption between byte writes yields either the complete old state or the complete committed result after recovery. Arbitrary corruption, torn bits, unreliable flashcart save caching and lost battery power are outside this model. The journal may retain old plain-text bytes. There is no secure erase.

Use the existing gb_publish interface for a completed larger temporary file under its standalone, closed-descriptor restrictions. The new single-call payload ceiling is 224 bytes. Ordinary write, truncate, append, rename, unlink, directory changes and the preparation of larger temporary files still have no general crash-atomic guarantee. Physical GBC validation is pending.

## Measurements against v0.6.5.8.2.5

| Metric | Before | After |
|---|---:|---:|
| Cartridge ROM | 262,144 | 262,144 |
| WRAM | 32,768 | 32,768 |
| Free fixed ROM | 123 | 99 |
| Free mapped resident ROM | 180 | 58 |
| Total resident headroom | 303 | 157 |
| Free bank 15 ROM | 15,886 | 15,264 |
| Factory GBX bytes | 108,502 | 108,656 |
| Editor bytes | 3,686 | 3,838 |
| diagsram bytes | 430 | 431 |
| storcheck bytes | 3,403 | 3,404 |
| Jump slots | 83 | 84 |

The 99 fixed bytes are fragmented. The largest contiguous fixed gap is 77 bytes. The 256-byte shared stack, four guard bytes, six IRQ bytes, 246-byte ordinary budget and 16 KiB maximum group workspace are unchanged. The editor bank holds the original text and edited copy. The transaction reuses existing chain scratch and cache. Factory apps still number 49.

### Editor

The existing benchmark uses sample and new as filenames. Counts include the complete command, loader, editor and return. Reported stack depth includes kernel work in the harness.

| Case | Instructions before | Instructions after | Peak bytes before / after |
|---|---:|---:|---:|
| Save | 170,458 | 172,081 | 66 / 67 |
| Cancel | 168,818 | 170,813 | 66 / 67 |
| Create | 165,887 | 162,015 | 66 / 67 |
| Read-only rejection | 105,971 | 107,936 | 44 / 45 |

The additional benchmark uses note and inserts one byte. The SM83 harness counts complete commands and all SRAM stores, including unchanged values. PyBoy measures inclusive frames from the editor detecting Start to the next G-Shell input poll. Three fresh trials agreed in each case. The two benchmarks use different filenames and data.

| Old → new bytes | Instructions before → after | SRAM writes before → after | Save frames before → after |
|---|---:|---:|---:|
| Missing → 1 | 165,902 → 162,050 | 17 → 42 | 7 → 6 |
| 5 → 6 | 170,116 → 171,739 | 12 → 52 | 5 → 5 |
| 47 → 48 | 186,655 → 188,262 | 66 → 142 | 6 → 6 |
| 100 → 101 | 205,099 → 209,650 | 115 → 248 | 6 → 6 |
| 199 → 200 | 241,086 → 248,805 | 214 → 446 | 6 → 7 |

### Other workloads

All 15 maintenance instruction samples and measured stack-copy traffic stayed identical. Boot remained 91 frames, recovery IPC 18, GBTop first draw 22 and its refresh intervals 19/19/20/19/19. G-Shell pwd/echo/ls home/cat/sdhello/sdargs/missing/clear/ls usr bin remained 4/4/5/5/11/12/9/4/41 frames across five trials each. Idle and draft worker dispatches remained 7 and 8 per 180 frames.

| Workload | Instructions both | Snapshot bytes both |
|---|---:|---:|
| Recovery IPC | 115,705 | 136 |
| G-Shell sdhello | 55,241 | 74 |
| GBTop first draw | 140,301 | 37 |
| GBTop steady first and second | 54,071 | 60 |
| GBTop steady third | 59,699 | 118 |

## Validation

The [SM83 cut matrix](../tests/test_replace.py) covered nine creation and replacement cases, 1,787 write boundaries and 899 repeated interruptions of the recovery path. Each cut ran compiled replay with fresh CPU state and an offline integrity check. Thirty-six selected cases ran complete harness boots. The [PyBoy recovery test](../tests/test_replace_pyboy.py) mounted eight interrupted images across the standard and 32 KiB SRAM headers. The [corruption tests](../tests/test_durability.py) covered damaged A5 sources, malformed A6 records, all 64 probe write boundaries on a full volume and 8/32/64/128 KiB SRAM geometries. The service harness injected 12,167 timer interrupts on the new path.

The original editor joypad test could press A before launch-key release had completed. It now waits for the input poll, verifies insertion on screen and checks persisted inline and promoted content. The editor conflict tests include a concurrent creation and two distinct inputs with the same length and additive checksum.

See [raw benchmarks](benchmarks/), [resource report](RESOURCE-REPORT.json) and [test results](TEST-RESULTS.txt). Reproduce the added benchmark from the repository root with the baseline tag available.

```sh
python -m tools.benchmark_replace 0.6.5.8.2.5 0.6.5.8.2.6 --output /tmp/replace.json
```

## Follow-on durability plan

The [agreed design direction](DESIGN-DIRECTION.md) calls for a unified copy-on-write/commit protocol for normal writes and metadata mutations. General crash-atomic behavior is not yet implemented. Compare copy-on-write and journal designs against the current bounded replacement, including exhaustion and interruption during reclamation, and preserve the existing guarantees until the new scheme passes fault-injection and migration gates.
