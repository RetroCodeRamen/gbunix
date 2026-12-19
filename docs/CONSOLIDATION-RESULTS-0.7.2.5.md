# Final kernel reclamation and shared input — 0.7.2.5

Baseline: published 0.7.2.4 (e9ccd22). This is the last dedicated
kernel reclamation/input consolidation milestone by owner decision.
The goal is room for features, not a new abstraction layer or speed record.

## Findings and implementation

- Resident space was only 640 bytes despite 11,712 free in the reserved
  service bank. Complete bounded virtual diagnostic builders (including
  live process path reads), resource ownership/counts, keyboard lookup/render,
  tile upload, row/page updates and boot-only SRAM geometry detection now
  use the existing leaf-service contract.
- Share fixed entry mapping across 31 bank-15 services. Preserve registers,
  adjust SDCC stack arguments, restore ROM bank 1 before mapped code resumes.
  Timer, emergency recovery, input polling and ownership checks remain
  resident. No service may yield, enter scheduling or nest bank thunks;
  bank references are audited and SRAM/SVBK independently restored.
- Independent input histories risk stale edges on handoff and repeated
  characters during mixed held/fresh presses. One frame sampler supplies
  held/pressed/released masks, snapshots held state on ownership change,
  and translates fresh logical keys centrally. Keep legacy raw calls,
  line editing, history, scrolling and the independent emergency chord.
- Add 3129 input_read (PAD, POINTER, TEXT) and 312C keyboard_show.
  SDK input.h defines a ten-byte event; mouse.h adds four bytes of cursor
  and acceleration policy. Desk consumes logical events and the rendered
  hotspot. System -> Exit to shell remains the deliberate ordinary exit.
- Correct stale /lib/abi text from 82 to 101 actual slots. Use matching
  saves and GBX. GBUFS 10 and GBX 4 remain unchanged; /rom is read-only,
  canonical paths retain editable overlays and native component update,
  restore and factory reset. No pre-1.0 migration required.
- Keep the advanced resident repair monitor intentionally. No RST
  dispatcher change, unsafe preemption, firmware alteration, additional
  banks or mandatory peripherals. External source IDs reserved, not
  represented as installed.

## Measured capacity

| Resource | 0.7.2.4 | 0.7.2.5 | Delta |
|---|---:|---:|---:|
| ROM total bytes | 262144 | 262144 | 0 |
| Fixed kernel free bytes | 322 | 1718 | +1396 |
| Mapped kernel free bytes | 318 | 928 | +610 |
| Total resident free bytes | 640 | 2646 | +2006 |
| Bank 15 free bytes | 11712 | 9398 | -2314 |
| Banked service entries | 17 | 31 | +14 |
| ROMFS application payload bytes | 122544 | 122578 | +34 |
| WRAM bytes | 32768 | 32768 | 0 |
| Additional fixed WRAM reserved | 0 | 0 | 0 |
| Desk GBX bytes | 3987 | 4021 | +34 |
| G-Shell GBX bytes | 3555 | 3555 | 0 |
| Editor GBX bytes | 3838 | 3838 | 0 |
| GBTop GBX bytes | 4016 | 4016 | 0 |
| Native recovery GBX bytes | 3043 | 3043 | 0 |
| Paint GBX bytes | 2510 | 2510 | 0 |
| Factory apps | 59 | 59 | 0 |
| Public ABI slots | 99 | 101 | +2 |
| GBUFS full-profile records/blocks | 112/240 | 112/240 | 0 |
| Process slots / max group workspace | 4 / 16 KiB | 4 / 16 KiB | 0 |

Resident headroom is 4.13 times baseline. This is relocation and shared
code, not a reduction of the complete cartridge. Desk is close to its
one-bank GBX limit; larger features should be separate native programs.

## Measured workloads

Instructions are SM83 harness counts; frames are median repeated
PyBoy runs (three or five). Same logical workloads and profiles.
Cover benchmark uses unchanged /boot/kernel.info in both releases
because /lib/abi has a corrected fingerprint.

| Workload | Instructions before | After | Frames before | After |
|---|---:|---:|---:|---:|
| Cold boot to prompt | — | — | 85 | 85 |
| pwd | 8679 | 8754 | 4 | 4 |
| echo hello world | 10800 | 10875 | 4 | 4 |
| ls /home | 16002 | 16077 | 5 | 5 |
| cat sample.txt | 19466 | 19541 | 5 | 5 |
| G-Shell sdhello | 38032 | 38167 | 8 | 8 |
| G-Shell sdargs alpha beta | 48430 | 48565 | 9 | 9 |
| ls /usr/bin | 122160 | 122235 | 18 | 18 |
| GBTop first draw | 128203 | 128727 | 19 | 19 |
| GBTop steady sample 1 | 54300 | 54705 | 19 | 19 |
| cat /proc/cpuinfo | 20678 | 20821 | 5 | 5 |
| cat /proc/meminfo | 57079 | 56806 | 10 | 11 |
| cat /proc/ps | 31721 | 31581 | 7 | 7 |
| cat /proc/1/status | 28521 | 28364 | 7 | 7 |
| cat /proc/rominfo | 25112 | 25195 | 6 | 6 |
| Launch Desk | 126007 | 126993 | 21 | 21 |
| Mouse step | 926 | 1003 | 2 | 2 |
| Open Paint | 113776 | 114849 | 18 | 19 |
| Paint ink | 2523 | 2587 | 3 | 3 |
| Paint move | 1799 | 1863 | 3 | 3 |
| Paint menu | 4183 | 4247 | 3 | 3 |
| Save Paint and return to Desk | 56666 | 57399 | 13 | 13 |
| Desk System menu | 40646 | 41277 | 8 | 8 |
| Exit to shell | 14762 | 14915 | 5 | 5 |
| echo abcdef >>tail | 169409 | 169612 | 22 | 23 |
| cat src >dest | 249316 | 249525 | 31 | 31 |

Raw native hello 27153 -> 27185 instructions; procdemo 96792 -> 96852.
Raw 255-byte overwrite 21362 -> 21366, with 538 identical SRAM byte stores
and eight ROM-bank writes. Inline append and promotion unchanged. Cover
stage/activate costs +4 instructions each with unchanged SRAM stores.
Editor save 146198 -> 146332, cancel 144913 -> 145045, create 138683 ->
138817, reject 80032 -> 80064. GBTop steady refresh median 19 frames,
recovery procdemo 14 frames, both unchanged. Worker dispatches in 180
idle frames 7 -> 7; draft frames 8 -> 7 with draft intact. These are
modest tradeoffs, not universal speed improvements.

Matched context snapshot traffic (written/read): 68/68 native procdemo;
41/41 G-Shell launch/return; 41/0 GBTop first launch; 30/30 steady sample 1;
41/0 Desk launch; 33/0 open Paint; 0/33 Paint return; 0/41 shell return;
86/86 redirected command. Unchanged.

## Stack and safety

256-byte shared stack, four-byte guard, six-byte timer allowance and
246-byte ordinary budget unchanged. Adversarial nested yield/sleep peaks
218 harness and 216 sampled PyBoy (same as baseline). Editor save 67,
GBTop draw 57, redirected command 72 bytes. Mouse step peak 34 -> 39 and
Paint launch 50 -> 52; whole graphics session 55 -> 59 sampled.
Recovery 51 harness/53 sampled, 18,964 IRQ checks, zero stack fault.
New complete relocated graphics/keyboard/proc producers passed 3,192
additional forced timer interrupts with correct restored banks.
No IRQ queue or asynchronous kernel reentry.

## Acceptance and reproducibility

The two new modules exercise invalid modes/pointers/ownership, held and
released edges, text translation, legacy interoperation, logical click,
and independently compiled C clients on actual PyBoy joypad input on both
profiles. Compiled reference verifies 101 jump addresses and 59 factory
metadata entries. Source-only isolated build compares 71 byte-identical
factory app/hook and distribution files (two ROMs, four saves, hardware
kit and four build metadata files). See [benchmark JSON](benchmarks/),
[input contract](INPUT.md), [banked rules](KERNEL-SERVICES.md) and
[physical qualification](HARDWARE-QUALIFICATION.md).

## Remaining limits and next slice

Frame snapshots can coalesce brief transitions; no automatic key repeat.
Native tasks remain trusted and cooperative. Dock external input and
disconnect validation belong to real device work. Compound filesystem
commands are not one transaction, though bounded durable write/cover
protections remain. Physical buttons, LCD and cartridge power loss remain
open. Next: 0.7.3 reusable native GUI controls, file picker and full-screen
app navigation; no further dedicated kernel-space/input consolidation.

## Final release gates

Final corrected suite: **87/87 modules passed**, including the actual
native PyBoy hardware diagnostics (11 automated and two simulated
interactive checks), both input clients, graphics, storage fault
injection, lifecycle, scheduling, and stack tests. All 24 qualification
cycles (12 per SRAM profile, eight rounds per cycle) passed integrity
checks. The first suite run had two version/layout fixture failures
and two host SDCC subprocess process-limit errors; the fixture assertions
were updated to verify the corrected ABI text and actual bank-15 tables,
the worker concurrency reduced, and the entire suite rerun successfully.
No runtime regression assertion was suppressed. PyBoy's optional
screenshot recorder was unavailable (Pillow); hardware tile, sprite,
input and storage assertions still ran. The test and qualification
records are [regressions](benchmarks/regressions-0.7.2.5.json) and
[qualification](benchmarks/qualification-0.7.2.5.json).
