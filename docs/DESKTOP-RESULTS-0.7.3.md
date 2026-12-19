# Desktop slice 0.7.3 — engineering measurements

Baseline: published v0.7.2.5 (bdae16ebf07477e4d0385225e595e09ddac0c3d9).
The roadmap pivots to native graphical applications; this is not a
prohibition on future kernel development.

## Findings and decisions

Desk's embedded directory listing was read-only and only browsed three
fixed directories. It had no path selection or child editor integration;
the executable already occupied 4,021 bytes in a 4 KiB bank. A first
combined browser/preview C build exceeded the linker arena. Splitting
into the native Files group leader, reusable picker SDK, and fileview
helper lets them fit independently. Files reaps the helper before
invoking the editor or executable, so the full nested desktop workflow
fits the four cooperative process slots. No new kernel services,
syscalls, GPU buffers, unsafe preemption or fixed WRAM are required.

The new label clips/pads and checks row bounds, the table renderer
supports shared controls, the shared pointer uses the prior event
contract, and the full-screen picker returns an absolute name to native
C callers. It performs no writes, preserves caller CWD, validates name
length and re-resolves selection/type before success. The separate
preview reads a bounded 160-byte prefix and closes its descriptor.
Edit and Run are explicit actions; kernel loader and editor validate
their actual input and native editor uses conditional replacement.
Ordinary graphical close returns to Desk; a deliberate System ->
Exit to shell returns to G-Shell.

## Measured capacity

| Resource | 0.7.2.5 | 0.7.3 |
|---|---:|---:|
| ROM bytes | 262144 | 262144 |
| Fixed resident free | 1718 | 1718 |
| Mapped resident free | 928 | 930 |
| Resident total free | 2646 | 2648 |
| Service bank free | 9398 | 9400 |
| RFS1 index bytes | 1188 | 1228 |
| RFS1 app payload bytes | 122578 | 127725 |
| Remaining archive padding bytes | 88202 | 83015 |
| WRAM / fixed WRAM added | 32768 / 0 | 32768 / 0 |
| GBX entries | 59 | 61 |
| Public syscall slots | 101 | 101 |
| Desk bytes | 4021 | 3801 |
| Files bytes | — | 3395 |
| fileview bytes | — | 1972 |
| Paint / editor bytes | 2510 / 3838 | 2510 / 3838 |
| G-Shell / GBTop bytes | 3555 / 4016 | 3555 / 4016 |
| Group slots / maximum workspace | 4 / 16 KiB | 4 / 16 KiB |
| Filesystem records/full profile blocks | 112/240 | 112/240 |

The 2 mapped and 2 service bytes are shorter release text, not a new
optimization pass. The 5,147-byte app payload increase includes Desk
shrinking 220 bytes and two new executables. ROM size remains 256 KiB;
two new canonical archive entries append after install (existing IDs
retained). Synthetic /rom IDs change accordingly; use fresh matching
saves/GBX. No format or ABI version change.

## Repeated benchmark comparisons

Instruction counts from the actual SM83 instruction harness; frames are
median repeated PyBoy runs. Desktop benchmark measures from actual click
sample through the next pointer poll of the expected owner; travel is
outside the interval. The old Places window and new Files are the
comparable logical action, not equivalent work.

| Workload | Before instructions | After instructions | Before frames | After frames |
|---|---:|---:|---:|---:|
| Cold boot | — | — | 85 | 85 |
| pwd | 8754 | 8754 | 4 | 4 |
| echo hello world | 10875 | 10875 | 4 | 4 |
| ls /home | 16077 | 16077 | 5 | 5 |
| cat sample.txt | 19541 | 19541 | 5 | 5 |
| G-Shell sdhello | 38167 | 38167 | 8 | 8 |
| ls /usr/bin | 122235 | 125951 | 18 | 19 |
| GBTop draw | 128727 | 128727 | 19 | 19 |
| GBTop steady sample 1 | 54705 | 54705 | 19 | 19 |
| Desk launch | 126993 | 123796 | 21 | 21 |
| Mouse step | 1003 | 1003 | 2 | 2 |
| Paint launch | 114849 | 114862 | 19 | 19 |
| Save Paint, return Desk | 57399 | 57444 | 13 | 13 |
| Desk System menu | 41277 | 41277 | 8 | 8 |
| Exit to G-Shell | 14915 | 14918 | 5 | 5 |
| Places Programs / Files launch | 45634 | 126869 | 8 | 19 |
| Next page | 37031 | 58090 | 6 | 9 |
| Close browser to Desk | 33052 | 52104 | 6 | 11 |
| Select file | — | 5533 | — | 2 |
| Open native preview | — | 94616 | — | 14 |
| Preview return Files | — | 65832 | — | 11 |

The more capable independently compiled browser is deliberately
slower than the old immediate embedded listing. The user-visible
selection response is two frames. Matched G-Shell, task monitor and
original graphics context snapshot traffic remain unchanged. New
Files open/close writes/reads 33 bytes in the parent snapshot;
preview open/return also writes/reads 33. Old Places required zero
snapshot traffic because it was not an independent application.

Raw native hello 27185 -> 27175, procdemo 96852 -> 96842 instructions,
procdemo still saves/restores 68/68 bytes. Editor save 146332 -> 146322,
cancel 145045 -> 145035, create 138817 -> 138807, reject 80064 -> 80054;
stack peaks unchanged (67/67/67/45). Idle worker dispatches 7 -> 7,
draft dispatches 7 -> 8 during 180 frames with draft unchanged.
The two added factory files account for longer directory listing.
All ten raw block redo workloads, four redirected shell workloads
and five cover workloads have identical instruction and SRAM write
counts. E.g. 255-byte overwrite 21366 instructions/538 stores,
cross-block overwrite 27286/552, redirect cat 249525/1306 and 31 frames.
Storage transaction and recovery code is not weakened for UI work.

## Stack, IRQ and physical tests

The new independent Programs flow peaks 72 harness and 76 sampled
PyBoy bytes (session); the old embedded viewer peaks 61 harness and
63 sampled. Selection 59 harness, preview 67, return to browser 72.
Desk/Paint session still peaks 59 sampled bytes. Recovery remains
51 harness/53 sampled, 18,964 IRQ checks and no fault. The 256-byte
shared stack, 4-byte guard, 6-byte timer allowance and 246-byte ordinary
budget are unchanged. File buffers static in respective executable
banks; no heap. Physical LCD, control timing, power loss and cartridge
qualification remain distinct from these emulator results.

The [desktop guide](DESKTOP-0.7.3.md) describes the SDK and limitations.
Remaining items include user-facing file creation/rename/delete,
file associations, bounded richer dialogs and more graphical utilities.
The preview is a prefix, not a full document reader. Browser pages reset
after actions. A nonzero child exit currently receives a generic error
notice; detailed status presentation is future UI refinement. The
fileview helper returns a selection action via exit status; invoking
it alone does not launch the editor. Future kernel or input changes
remain available as justified by feature requirements.

## Final qualification

- [All 88 regression modules](benchmarks/regressions-0.7.3.json) passed, including the new independently compiled picker client and real native GUI workflow on both SRAM profiles. No tests were skipped by the regression runner. Two preliminary GUI test fixture corrections (native probe drawing and shell PATH placement) were completed before the final suite.
- [24 qualification cycles](benchmarks/qualification-0.7.3.json) passed, 12 on each profile, eight rounds per cycle (192 rounds). Native hwtest passed 11 automatic and two simulated interactive checks. Physical LCD/joypad and cartridge qualification remain outstanding.
- Adversarial nested sleep/yield: 218-byte instruction harness peak; 11,926 bytes each of save/restore traffic. Real PyBoy native deep/shallow tasks and recovery: sampled peak 216 bytes; 47 timer IRQ checks and 97 restores. Forced IRQ tests include 3,192 checks around the banked graphics, keyboard and virtual process producer. No extra interrupt stack or preemption introduced.
- Real screenshots: [Desk](screenshots/0.7.3/desk.png), [Files](screenshots/0.7.3/files.png), [preview](screenshots/0.7.3/file-preview.png).
- Independent source-only rebuild: [73 byte-identical artifacts](benchmarks/reproducibility-0.7.3.json), including 61 GBX files, one GBH, two ROMs, four saves, physical qualification ZIP and four compiled layout/symbol files. `tools.verify_reference` passed: all 101 public syscall slots and all 61 cataloged factory executables.

## Linked application WRAM maps

Measured from actual final SDCC maps; each packaged executable was compared against the version's compiled factory copy. Each live process reserves a 4,096-byte bank; omitted zero data means GBX disk length alone does not measure bank occupancy. Values include the CRT and alignment in high-water, not the separate shared stack.

| App | Code | Static data | Bank high-water | Free at bank tail |
|---|---:|---:|---:|---:|
| Desk 0.7.2.5 | 3951 | 68 | 4084 | 12 |
| Desk 0.7.3 | 3731 | 55 | 3863 | 233 |
| Files 0.7.3 | 3323 | 373 | 3765 | 331 |
| fileview 0.7.3 | 1900 | 275 | 2243 | 1853 |

See [linked maps](benchmarks/linked-ui-0.7.3.json) and [SDCC compiler stack allocation audit](benchmarks/stack-audit-0.7.3.json). New picker and viewer largest explicit negative ADD SP are 11 bytes per routine; this is not a call-depth estimate. The independent resource report also matched byte-for-byte.
