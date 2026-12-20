# WRAM ownership and workspaces — Alpha 0.7.4

[Graphics](GRAPHICS.md) reserves 4,096 pattern bytes and 2,048 map and attribute bytes in VRAM. Application buffers live in existing executable arenas. [Input](INPUT.md) reuses C003/C004 for the shared previous/current button sample; a ten-byte native event lives in caller WRAM. The former independent C696 poll byte is unused. Graphics itself reserves no additional fixed WRAM. The trusted recovery entry reserves one byte at CB6E. The resident ROM has 1,613 fixed and 930 mapped bytes free. See the [current inventory](RESOURCE-REPORT.json).

See [stack safety](STACK-SAFETY.md) for the current fixed WRAM map. CB80–CB84 holds the SP probe, lowest sample, fault code and parent SP mirror. CF00–CF03 holds the guard. Bank 6 reserves bytes 0 and 1 of each 256-byte snapshot for integrity data. CB85 holds the emergency chord counter. [Streams](STREAMS.md) use CB88–CB9A for 19 bytes of endpoint state, CBA0–CBBF for a 32-byte read cache and CBC0–CBFF for a 64-byte ring. CB86–CB87 hold the handoff request and launch count. See the [handoff measurements](SHELL-HANDOFF.md). Bounded replacement reuses chain scratch and the CD00 cache. The editor keeps a separate 200-byte original in its own WRAM bank. The [scheduler](SCHEDULER.md) reserves uncollected exit identities independently of the physical workspace pool. Earlier release measurements below are historical.

GB/UNIX targets the Game Boy Color's 32 KiB WRAM, not a flat 32 KiB heap. The fixed C000–CFFF window contains the kernel, scratch buffers and active stack. D000–DFFF maps one of seven switchable banks via SVBK (FF70). Native code is trusted and must not manipulate mapper or interrupt registers directly.

## Allocation policy

| Bank | Standalone native application | Cooperative group |
| --- | --- | --- |
| 0 | Fixed kernel and active stack | Fixed kernel and active stack |
| 1 | Primary image/heap (shell reservation when idle) | PID 1, or persistent shell / attached foreground app |
| 2–4 | Extra code or allocatable data | PIDs 2–4 when live; otherwise loanable workspace |
| 5 | Extra code or allocatable data | Loanable workspace |
| 6 | Extra code or allocatable data | Task context snapshots |
| 7 | Terminal hook reservation | Terminal hook reservation |

Standalone programs retain the existing five-page allocator, minus extra code banks; compact SDCC images reserve the primary arena, so do not assume a primary bump heap. Group allocation searches banks 5, 4, 3, 2 in that order and skips live task images and existing leases. Since V11 M1b one ownership byte per pool bank (BANKOWN, see `dist/PROCESS-LAYOUT.json`) records the owning descriptor and whether the bank holds its executable or a workspace lease, so bank 5 can carry either, never both. Use mem_info(MEM_BANK_OWNER+b) for the owner PID. A process may hold multiple pages. A launch takes the lowest free bank and returns SPAWN_NOMEM (-4) if none is free. Allocation clears the entire page. A task can read/write/free only its own lease, and must be mapped to its own code bank. Leases persist across yield/sleep/block and are released on exit, kill, group teardown, attached root return or bgstop. Root return does not release a worker's lease. Free does not erase bytes immediately; the next allocation clears them. No scheduling occurs inside a bank-copy API; the timer interrupt does not access banked WRAM. Bank 1 is restored for standalone copies, current PID bank for group copies. Bank 1 remains reserved for the root; banks 6 and 7 remain reserved in group mode. PIDs are logical identities independent of executable banks (V11 M1b). No live image or lease is relocated or evicted.

## C interface

Include [memory.h](../c_sdk/sdcc/memory.h). All functions use SDCC call(0). Allocation returns a bank number or -1, free returns 0 or -1, read/write return the byte count or -1. Use a static buffer within the current D000–DFFF arena, not a stack local in fixed WRAM. Offset is 0–4095, count 0–255, offset+count <=4096, buffer+count <=E000. Calls never cross pages automatically.

```c
#include "memory.h"
static unsigned char buf[32];
int example(void) {
    int page = bank_alloc();
    if (page < 0) return 1;
    buf[0] = 42;
    if (bank_write(page, 0, buf, 1) != 1) {
        bank_free(page);
        return 2;
    }
    buf[0] = 0;
    if (bank_read(page, 0, buf, 1) != 1 || buf[0] != 42) {
        bank_free(page);
        return 3;
    }
    return bank_free(page) != 0;
}
```

## Live accounting

`pages` displays eight role characters in bank order and the PID owning bank 5 (executable or lease; 00000 when free). The same fields appear at the end of /proc/meminfo (scroll the shell to see them). Example idle map KS.....H. With persistent shell, one worker leasing banks 4 and 5: KST.DDXH.

| Character | mem_info(bank) | Meaning |
| --- | ---: | --- |
| . | 0 | Free for allocation in current mode (a shell must launch an app first) |
| K | 1 | Fixed kernel |
| C | 2 | Native code/data arena |
| D | 3 | Leased workspace |
| X | 4 | Context snapshot reservation |
| H | 5 | Hook reservation |
| T | 6 | Live cooperative task |
| S | 7 | Shell reservation |
| R | 8 | Reserved root slot (when exited) |

mem_info(8) returns the bank-5 workspace owner (0 none, 1 standalone, 1–4 in group); code occupying bank 5 is not a workspace owner. mem_info(10), mem_info(11), and mem_info(12) return workspace owners for banks 2, 3, and 4 respectively; standalone returns 1 if leased. mem_info(9) returns current stack pointer minus CF00, or -1 outside CF00–CFFF. The sample includes the query call frame, is not a peak watermark, and does not guarantee headroom for future calls or the timer ISR. Keep stack use bounded and allow interrupt headroom. Fields 14 and 15 report estimated peak depth and interrupt-adjusted headroom. Field 13 stays invalid.

GBTop 0.6.5.8.1 shows free and workspace KiB and the eight-bank map: PID for task/workspace, R reserved, - free. Page reservations, not byte-level heap use. No extra fixed WRAM.

## Current limits and tests

V11 M2d adds three fixed-WRAM scheduler bytes inside the existing process table reservation: QLEFT, PREEMPT and ISCR (C9F5–C9F7, table 215 → 218 bytes). Bank 6 context pages, the shared stack and the descriptor count (9) are unchanged. Group members can now be preempted by the timer at validated application instructions, so ownership rules for raw hardware now also require IME off around raw mapper use (see [ABI](ABI.md)). The text below describes 0.7.4.

Software ownership is not hardware isolation. Native code can bypass it by directly accessing hardware, which violates the ABI. No preemption, automatic relocation, compaction, general banked heap or device ownership arbitration added in this release. Compiler passes can use up to 20 KiB standalone workspace plus bounded source/output streams through GBUFS; group mode offers up to 16 KiB workspace when only the root is running, or 4 KiB when all four executable slots are occupied. Every additional live child reduces the workspace ceiling by 4 KiB.

[test_resources.py](../tests/test_resources.py) compiles actual SDCC programs and checks five-page allocation/exhaustion, bounds, zero-on-reuse, multiple leases, launch exhaustion without overwriting live memory, blocking and exit, kill/PID reuse, foreground attachment and bgstop, role/stack queries and actual PyBoy mapping. Physical GBC validation pending. GBUFS v10 unchanged.

## 0.6.5.4 lifecycle reservations

Fixed WRAM C9A8–C9D5 (46 bytes) holds four parent links, terminal owner, launch mode, pending foreground exit mask and a 38-byte argument staging buffer (including one reserved byte). Bank 6 D600–D697 (152 bytes) stores four argument snapshots, within the existing context bank. No additional WRAM bank, process slot or cartridge storage is reserved. Blocking and lifecycle code occupy previously unused space in fixed ROM bank 0. The 32-line output buffer is unchanged.

## 0.6.5.8.2: identity and exit retention

C9E7–C9EE holds four little-endian 15-bit generation counters. C9EF holds the unreaped-exit ownership bitmask. Nine extra fixed WRAM bytes; no extra task bank, workspace page or context storage. A protected exit may prevent PID reuse even when its bank is physically free/loanable. The bank ownership display reports physical roles, not launch eligibility. GBTop is 3765 bytes including its 8-byte header; G-Shell stays 3714 bytes. Resident ROM code was consolidated to fit the existing fixed/mapped kernel banks; no ROM expansion.

## Maintenance 0.6.5.8.2.1

256-byte task stack reservation and context slots unchanged; transfers copy only bytes at or above saved SP. GBTop 3888 B, G-Shell 3730 B. Exact layout in dist/KERNEL-LAYOUT.json: 433 free bytes in fixed code/data region 0150–3FFF, 383 in mapped 4000–7FFF. Fixed gaps fragmented. No added WRAM reservation.

## Stabilization 0.6.5.8.2.2

No additional fixed WRAM allocation. The editor GBX grows from 3,446 to 3,686 bytes and remains in one app bank. Observed instruction-harness peak stack use for the tested save/cancel/create paths is 66 bytes (previously 65); this is not a worst-case bound or hardware guard. Resident ROM free space remains 433 fixed + 383 mapped bytes.

## Stabilization 0.6.5.8.2.3

Bank 0 fixed code/data has 361 bytes free, bank 1 has 826 bytes free (1,187 resident bytes total). Bank 15 reserves 16,384 cartridge ROM bytes for bounded leaf services, with 498 emitted and 15,886 free. The existing 256-byte stack and WRAM map are unchanged. Fixed timer interrupt code remains reachable regardless of ROM mapping. Banked calls use one extra 16-bit return frame, plus transient AF saves; process-name inspection saves and restores the caller's actual SVBK. Observed peak stack on the maintenance workloads is unchanged, including 57 bytes for GBTop. This is not an interrupt-inclusive worst-case proof. See [service architecture](KERNEL-SERVICES.md).

## Overlay lifecycle (0.7.2.2)

C0A0–C0AA (11 bytes) hold transient descriptor, copy-up block/length, source and directory identity scratch. There is no new bank reservation or task slot; block preparation uses existing IOBUF and CACHE. The 0.7.2.2 fixed/mapped ROM headroom was 848/301 bytes and service bank 15 retains 12,166 bytes. The stack reservation, four-byte guard and six-byte timer allowance remain unchanged.

## 0.7.2.3 recovery and redo

No new fixed WRAM or arena. Recovery is a compact native GBX with bounded static buffers for compare-and-replace; ordinary inline redo uses the existing CD00 cache and the shared SRAM journal extension. The kernel shares editor primitives, pool/record counts and rmdir, and moves bounded numeric monitor output to bank 15.

## 0.7.2.5 block redo

No added WRAM, data block reservation, process slot or arena. AB and AC use the existing CD00 cache, CB30–CB45 chain scratch and BE05 shared SRAM journal; AD/AE reuse the cover/history scratch. Bank 15 holds bounded delta staging/replay and prepared-cover validation, with fixed mapper leaves and returns. The 256-byte shared stack, four-byte guard and six-byte timer allowance are unchanged.

## Desktop pivot 0.7.3

No additional fixed WRAM or kernel syscall. File selection retains path, nine names, pagination and row staging in the native application bank. The independent preview holds a 160-byte read buffer in its own bank. Files reaps preview before spawning the editor or chosen executable, retaining four cooperative slots and their existing stack/guard reservations. See [desktop guide](DESKTOP-0.7.3.md).

## GBUI 0.7.4

All UI data remains in application banks: common window/menu/modal routines link only when referenced. The file copy stage uses a 128-byte buffer, and prompt uses a 38-byte private buffer. The existing four process slots, 256-byte stack reservation, no added fixed WRAM, and foreground canvas ownership are unchanged. The empty-directory guard reads bank-6 saved CWDs under DI and restores the caller mapping before filesystem mutation. See [GBUI](GBUI.md) and the [current report](RESOURCE-REPORT.json).

### M2d.1: ordinary child bump allocation

An ordinary relocatable native image can grow the high end of its own executable extent using raw sys_alloc. The allocator reserves and zeroes whole 16-byte granules, does not cross a neighbor or bank boundary, and updates the existing descriptor extent atomically. No live address moves. Admission checks reject compact and leader children, inactive processes, mismatched mappings and leased banks. Memory is reclaimed with the complete extent at process exit or kill. This is a bounded contiguous arena, not a malloc/free or cross-bank heap.

The factory procdemo now uses runtime IPC between two relocatable instances, rather than a hardcoded PID pair. The independently compiled legacy pair remains a regression fixture. The later GBX6 segmented candidate migrates cbank and fardemo to independently relocated members; each reserves a descriptor slot but only one is scheduled. See [GBX6 development](GBX6-SEGMENTED-DEVELOPMENT.md).
