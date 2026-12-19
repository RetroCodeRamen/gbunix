# Graphics engineering report for v0.7.0

Compared with v0.6.5.9.1 at `998ba92cdff76f6dcc1b66da74ff91429c477b8c`. The previous release passed all 69 modules in an isolated export before development. The owner reported success on the pre-graphics handheld test. No specific coverage is inferred from that report. The graphics results below come from an instruction harness and PyBoy.

## What changed

Three new terminal-owner calls and a [shared SDK](GRAPHICS.md) let independent GBX programs use the second CGB tile map. Desk starts Paint, Edit and GBTop through normal foreground launch and wait. Paint displays its exact saved tile representation in a small preview. A complete image uses 68 bytes and fits the existing conditional journal operation.

The initial graphics implementation selected the console on every legacy raw blit. A regression demonstrated that an unrelated task could therefore hide a foreground canvas. Selection now occurs in the owner-checked terminal refresh and in explicit lifecycle cleanup. The original blit only changes the text map. The restoration routine lives in fixed ROM. No mapper changes or scheduler calls occur while a graphics transfer is active.

## Resource comparison

| Resource | 0.6.5.9.1 | 0.7.0 |
|---|---:|---:|
| ROM / WRAM / VRAM (KiB) | 256 / 32 / 16 | 256 / 32 / 16 |
| Fixed ROM free (bytes) | 1,859 | 1,845 |
| Mapped resident ROM free | 2,542 | 2,230 |
| Combined resident free | 4,401 | 4,075 |
| Bank 15 free | 12,858 | 12,862 |
| Factory payload bytes | 111,049 | 116,668 |
| Factory GBX count / public calls | 55 / 89 | 57 / 92 |
| G-Shell / GBTop / Edit bytes | 2,931 / 4,016 / 3,838 | 2,931 / 4,016 / 3,838 |
| Desk / Paint bytes | — | 3,109 / 2,510 |
| Process slots / maximum group workspace | 4 / 16 KiB | 4 / 16 KiB |
| Adversarial stack bytes, harness / PyBoy | 218 / 216 | 218 / 216 |

All 55 earlier GBX images retain their bytes and IDs. Two appended entries move the aligned font ROM offset from 24000 to 28000 hex. The additional 6,144 bytes of VRAM consist of 4,096 pattern bytes and two 1,024-byte map planes. Fixed WRAM growth is zero. GBX remains version 4 and GBUFS remains version 10. See the [inventory](RESOURCE-REPORT.json).

## Existing workloads

Instruction counts use the SM83 harness. PyBoy frames include submission through input readiness where applicable. Command medians use five runs. Boot and first draw are separate recorded events. The harness models a simplified LCD and timer and cannot predict physical timing.

| Workload | Old instructions | New instructions | Old frames | New frames |
|---|---:|---:|---:|---:|
| Boot to input | — | — | 84 | 84 |
| pwd | 8,588 | 8,588 | 4 | 4 |
| echo hello world | 10,693 | 10,693 | 4 | 4 |
| ls /home | 14,649 | 14,649 | 5 | 5 |
| cat sample.txt | 18,249 | 18,249 | 5 | 5 |
| sdhello from G-Shell | 36,280 | 36,290 | 8 | 8 |
| sdargs alpha beta | 46,694 | 46,704 | 9 | 9 |
| Missing command | 16,881 | 16,897 | 5 | 5 |
| clear | 12,211 | 12,211 | 4 | 4 |
| ls /usr/bin | 111,010 | 114,437 | 17 | 17 |
| GBTop first draw | 126,472 | 126,482 | 19 | 19 |
| Replace 199 bytes | 226,463 | 226,458 | 7 | 7 |

The larger directory costs 3,427 extra instructions (+3.09%). GBTop refresh intervals changed from 19/19/19/19/18 to 19/19/19/20/18 frames. The median stayed at 19. Both builds copied 37 stack bytes each way for sdhello and 68 each way for procdemo. The nested sleep and yield workload saved and restored 11,926 bytes each way on both builds. The six ROM recovery workloads retained their instruction counts.

[Instructions](benchmarks/maintenance-0.7.0-instructions.json) · [Frames](benchmarks/maintenance-0.7.0-frames.json) · [Editor](benchmarks/maintenance-0.7.0-editor.json) · [Replacement](benchmarks/maintenance-0.7.0-replace.json) · [Recovery](benchmarks/maintenance-0.7.0-recovery.json) · [Handoff](benchmarks/maintenance-0.7.0-handoff.json) · [Streams](benchmarks/maintenance-0.7.0-streams.json)

## New actions

Three PyBoy trials gave identical frame counts. The timer starts at shell submission or detected button press and ends at the next relevant input poll. Typing time is excluded. The benchmark releases the button immediately after detection. A deliberate hold adds time. These actions had no earlier equivalent.

| Action | Instructions | Frames | Snapshot bytes saved / restored | Harness stack bytes |
|---|---:|---:|---:|---:|
| G-Shell to Desk | 116,719 | 20 | 37 / 0 | 55 |
| Desk to Paint | 117,040 | 19 | 25 / 0 | 50 |
| Ink a pixel | 2,523 | 3 | 0 / 0 | 44 |
| Move one cell | 1,799 | 3 | 0 / 0 | 44 |
| Open menu | 4,183 | 3 | 0 / 0 | 46 |
| Save and redraw Desk | 62,548 | 14 | 0 / 25 | 55 |
| Desk to G-Shell | 14,663 | 5 | 0 / 37 | 35 |

The PyBoy workload sampled a 54-byte session peak. The reservation remains 256 bytes with four guard bytes and six bytes reserved for the timer, leaving 246 for ordinary execution. Interrupts can run between VRAM byte writes. Neither sampled peaks nor the [SDCC frame inventory](benchmarks/stack-0.7.0-sdcc.json) establish a worst-case bound. See [raw graphics results](benchmarks/graphics-0.7.0.json).

## Validation

The new tests cover source and destination boundaries, busy STAT retries, interrupt masking, bank restoration, background rejection, page ownership, all four icon tiles, malformed input, a first-save conflict, storage exhaustion and replacing existing art. Both SRAM profiles ran Desk and all three child paths, checked the preview against independently encoded bytes, reloaded the battery file in a fresh emulator and confirmed discard preserved the image. A separate native child exited with its canvas selected. A spinning graphics child exercised manual recovery.

A clean build regenerated the artwork, compiled the entire application set and hook and rebuilt the system from source in an empty directory. All executables, both ROMs, four saves, the hardware kit, symbols, layout data, manifest and resource report matched byte for byte. The reference verifier checked 92 jump destinations and all 57 compiled program records. See [test results](TEST-RESULTS.txt) and the [cold-boot trials](benchmarks/qualification-0.7.0.json).

Physical display timing, flashcart persistence and controls still need [handheld testing](HARDWARE-QUALIFICATION.md). Use a disposable save. Check the live preview, text restoration, all three launcher entries and picture reload before extending the UI.
