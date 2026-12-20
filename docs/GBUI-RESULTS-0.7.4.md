# GBUI native desktop toolkit — engineering results, 0.7.4

Baseline: published v0.7.3 (7d264420d6cb51a5e4b6bad1f75e46ed34614c17).
The owner chose standardized full-screen application windows, menus/title
bars and smaller modals. [GBUI alpha 1](GBUI.md) is an original SDK for
this native OS, not a port of GTK or an overlapping compositor.

## Architecture and corrected defects

The reusable toolkit lives in independently linked SDCC library modules.
It draws bounded tile rectangles, uses the unified input event contract
and the existing foreground terminal ownership, and yields in pointer
polls. Dialogs consume outside events, caller redraws covered content;
text entry uses the existing full-screen console keyboard. No framebuffer,
new syscall, fixed WRAM or desktop daemon is introduced. Pixel-art and
game canvases can use the lower-level graphics API.

The combined Files application initially exceeded the 4 KiB executable
arena. The compact one-button notice, shared picker state and independent
fileops/filecopy helpers fit; Files reaps each helper before starting
Edit, Run, Copy or Paint. This retains four task slots (G-Shell, Desk,
Files, one active helper). The SDCC-generated signed compound loop
condition was also reproduced reopening preview after Close; the
explicit success/Tools/otherwise return branches avoid the clobbered
HL comparison. Both old browser and new toolkit interactions are tested.

File operations use native mkdir, conditional replace, A8 same-parent
rename, unlink/rmdir and explicit confirmation. Copy checks every chunk,
closes descriptors, and publishes an absent new path by renaming a
stage in its destination directory. It refuses collisions and does not
truncate existing destinations. A failed live copy attempts stage
cleanup; interrupted/refused cleanup may leave .gbcopy. The source is
not a locked snapshot. An atomic cross-directory move, configurable
association registry and in-canvas text widget are not claimed.

Three filesystem corrections were identified by the integration and
adversarial tests. Rmdir now scans active, return and initialized saved
CWDs before removing an empty directory; unstarted peers are refused,
and mapper state is restored on every branch. Mutation guard used the
builder's console OUT at C005 instead of the redirected-output stream
owner due to a global symbol collision; explicitly distinct constants
now restore the intended nonforeground/background/stream/FD guard.
The 64th factory program exposed the BFFF flag/probe collision; the
index-127+ flags spill to BDD6–BDFE, retaining both BDFF/BFFF probe
locations at reserved byte 511 of data blocks and all previous flag
addresses. Full-capacity writes with a live spill flag, boot/restoration
of the last factory record, and A8 replay cuts exercise this correction.

## Capacity

| Resource | 0.7.3 | 0.7.4 |
|---|---:|---:|
| ROM bytes | 262144 | 262144 |
| Fixed resident free | 1718 | 1613 |
| Mapped resident free | 930 | 930 |
| Resident total free | 2648 | 2543 |
| Service bank free | 9400 | 9400 |
| RFS1 index bytes | 1228 | 1288 |
| Archive application payload | 127725 | 137060 |
| Remaining archive padding | 83015 | 73620 |
| Font offset | 163840 | 180224 |
| WRAM / new fixed bytes | 32768 / 0 | 32768 / 0 |
| Factory GBX | 61 | 64 |
| Public calls | 101 | 101 |
| VFS IDs before root sentinel | 9 | 6 |
| Group slots / workspace ceiling | 4 / 16 KiB | 4 / 16 KiB |
| GBUFS records / full profile blocks | 112 / 240 | 112 / 240 |

The 105-byte resident increase includes the saved-CWD check, additional
factory initials and the flag spill branch. The flag table addresses
128 current nodes (127 direct, one spill), and reserves 40 further
spill bytes, of which only six can be addressed before the VFS root
sentinel. Plan future catalog growth before exhausting those IDs.
Archive payload increases 9,335 bytes without increasing cartridge size.
GBX 4/GBUFS 10 remain; current saves and binary sets must match.

| Native application | Old GBX | New GBX | New linked arena high water | Bank tail free |
|---|---:|---:|---:|---:|
| Desk | 3801 | 3801 | 3863 | 233 |
| Files | 3395 | 3703 | 4019 | 77 |
| fileview | 1972 | 2340 | 2611 | 1485 |
| fileops | — | 3633 | 3660 | 436 |
| filecopy | — | 2718 | 3058 | 1038 |
| guidemo | — | 2190 | 2198 | 1898 |
| Paint | 2510 | 2628 | 2662 | 1434 |

Arena high water includes linked code and static/initialized areas; GBX
sizes omit zero tails. Files is particularly tight, so richer widgets
should be kept selectively linked, rather than linked wholesale into
every program. G-Shell 3,555, editor 3,838, GBTop 4,016 bytes unchanged.

## Matched measurements

SM83 harness counts are actual executed instructions, not theoretical
cycles. PyBoy counts are median repeat runs at normal CGB speed.
Click timing starts at the actual detection sample and ends at the
expected owner's next poll; pointer travel is excluded. Baseline
graphics and recovery are independently re-run on the clean 0.7.3 build;
other paired workloads use the tagged symbols and ROM.

| Workload | Old instructions | New instructions | Old frames | New frames |
|---|---:|---:|---:|---:|
| Cold boot | — | — | 85 | 85 |
| pwd | 8754 | 8754 | 4 | 4 |
| echo hello world | 10875 | 10875 | 4 | 4 |
| ls /home | 16077 | 16077 | 5 | 5 |
| cat sample.txt | 19541 | 19541 | 5 | 5 |
| sdhello from G-Shell | 38167 | 38175 | 8 | 8 |
| ls /usr/bin | 125951 | 131780 | 19 | 20 |
| GBTop draw | 128727 | 128735 | 19 | 19 |
| GBTop steady sample | 54705 | 54705 | 19 | 19 |
| Desk launch | 123796 | 123804 | 21 | 21 |
| Mouse step | 1003 | 1003 | 2 | 2 |
| Paint launch | 114862 | 116569 | 19 | 19 |
| Save Paint, return Desk | 57444 | 57444 | 13 | 13 |
| Desk System menu | 41277 | 41277 | 8 | 8 |
| Exit to G-Shell | 14918 | 14918 | 5 | 5 |
| Open Files Programs | 126869 | 130476 | 19 | 19 |
| Next page | 58090 | 57967 | 9 | 9 |
| Return Desk | 52104 | 52139 | 11 | 11 |
| Select file | 5533 | 5582 | 2 | 2 |
| Open preview | 94616 | 99219 | 14 | 15 |
| Return Files | 65832 | 65522 | 11 | 11 |
| Open File Tools | — | 127710 | — | 19 |
| Open delete modal | — | 14479 | — | 4 |
| Cancel/redraw modal | — | 60289 | — | 10 |
| Return from Tools | — | 45048 | — | 10 |

Ordinary hello/procdemo 27175/96842 to 27177/96844; procdemo still
copies 68/68 stack bytes. G-Shell/editor/monitor matched snapshot traffic
unchanged. Desk→Files copies 33 bytes each direction; Files→preview
copies 33→34 each direction. File Tools copies 34 each direction; modal
open/dismiss copies zero. Desktop harness peak 72→81 bytes, repeated
sampled PyBoy peak 76→85 (longer Tools scenario). Desk/Paint session
sampled peak 59→61. Recovery retains 51 harness/53 sampled, 18,964
timer checks, no fault. Shared 256-byte stack, 4-byte guard, 6-byte
timer allowance and ordinary 246-byte budget unchanged.

Editor save 146322→146332, cancel 145035→145045, create 138807→138809,
reject 80054→80056; stack peaks 67/67/67/45 unchanged. Ten raw storage
workloads are instruction- and SRAM-store-identical, including 255-byte
overwrite 21366/538 and cross-block overwrite 27286/552. Shell append
and redirect add only 18–20 instructions, no changed median frames or
SRAM stores (redirect cat 249525→249543/1306 stores, 31 frames).
Cover workloads add 6–10 instructions, no changed SRAM stores.
Idle worker dispatches 7→7; draft dispatches 8→7 (180 frames, draft
unchanged); GBTop refresh remains 19–20 frames. Directory listing cost
rises from three more archive nodes and flag-address branching.

Raw results: [maintenance](benchmarks/maintenance-0.7.4.json),
[frames](benchmarks/maintenance-frames-0.7.4.json),
[editor](benchmarks/editor-0.7.4.json),
[block redo](benchmarks/blockredo-0.7.4.json),
[desktop](benchmarks/desktop-0.7.4.json),
[graphics](benchmarks/graphics-compare-0.7.4.json),
[recovery](benchmarks/recovery-stack-compare-0.7.4.json),
[linker maps](benchmarks/linked-ui-0.7.4.json).

