# GB/UNIX v0.6.5.9.1 engineering results

The comparison uses v0.6.5.9 at 47dad2101eb9673375cfde0bedeb02b40d19bdfb. Both builds use 256 KiB ROM, 32 KiB WRAM, four cooperative slots, up to 16 KiB group workspace, GBUFS 10, GBX 4, 89 public calls and 55 factory executables. Physical GBC validation is still required. See the [test kit](HARDWARE-QUALIFICATION.md).

## What changed

Previously every directory lookup synthesized a record for each writable slot and each candidate factory entry. Listing /usr/bin could map the same immutable record repeatedly for its name, shadow check and type. The new SRAM walk steps through 64-byte records directly, checking the initial byte before parent and full name. A 55-byte resident table filters impossible factory names. Every candidate still goes through the validated banked reader and an exact name comparison. Writable records take precedence. The listing keeps the selected record during the shadow check, reads the type before output and preserves the iterator position.

The kernel emitter uses a sizing pass to identify local symbolic jumps that fit a signed byte displacement. It checks scope, condition and final range during emission. The ABI table, timer vector, extension region with IR routines and service bank remain outside this conversion. The independent C subset compiler relocates code and data references when shortening jumps in a GBX bank. SDCC output is unchanged.

## Bytes

| Resource | 0.6.5.9 | 0.6.5.9.1 | Difference |
|---|---:|---:|---:|
| Free fixed ROM | 1,321 | 1,859 | +538 |
| Free mapped ROM | 2,060 | 2,542 | +482 |
| Combined resident free | 3,381 | 4,401 | +1,020 |
| Free in service bank 15 | 12,860 | 12,858 | −2 |
| Factory GBX payload | 112,677 | 111,049 | −1,628 |
| Fixed WRAM for streams | 115 | 115 | 0 |
| uniq | 4,045 | 3,900 | −145 |
| wc | 3,144 | 3,023 | −121 |
| grep | 2,752 | 2,642 | −110 |
| head | 3,338 | 3,208 | −130 |
| G-Shell / GBTop / editor | 2,931 / 4,016 / 3,838 | 2,931 / 4,016 / 3,838 | 0 |

The builder shortened 1,069 jumps before accounting for other code and data changes. An independent audit decoded each final relative target and verified the label and ROM bank. The largest contiguous free fixed region is 1,287 bytes. The mapped region has a single free span. The complete executable sizes include eight-byte headers. Nineteen program images changed.

## Matched workloads

The harness counts instructions, independent of their cycle lengths. PyBoy measures frames from the indicated event. Interactive command numbers are medians of five submissions. Stream figures use one START-to-input run per workload. The release comparison re-ran the previous version's stream and handoff benchmarks and reproduced the stored JSON files. See [raw measurements](benchmarks/).

| Workload | Old instructions | New instructions | Old frames | New frames |
|---|---:|---:|---:|---:|
| Boot to G-Shell input | — | — | 89 | 84 |
| restart | 116,386 | 95,833 | 19 | 15 |
| restart /usr/bin/gsh | 109,627 | 93,803 | 18 | 15 |
| pwd | 8,588 | 8,588 | 4 | 4 |
| echo hello world | 10,693 | 10,693 | 4 | 4 |
| ls /home | 14,837 | 14,649 | 5 | 5 |
| cat sample.txt | 18,260 | 18,249 | 5 | 5 |
| ls /usr/bin | 281,876 | 111,010 | 45 | 17 |
| Missing executable | 47,159 | 16,881 | 10 | 5 |
| sdhello from G-Shell | 55,536 | 36,280 | 11 | 8 |
| sdargs alpha beta | 65,910 | 46,694 | 12 | 9 |
| GBTop first draw | 142,311 | 126,472 | 22 | 19 |
| Recovery procdemo | 116,231 | 99,173 | 18 | 15 |
| Editor save | 171,597 | 149,731 | — | — |
| Replacement starting at 199 bytes | 248,321 | 226,463 | 7 | 7 |
| echo into wc | 233,875 | 152,954 | 35 | 22 |
| cat into grep | 309,108 | 237,533 | 45 | 32 |
| wc with redirected input | 248,371 | 190,486 | 36 | 26 |
| Copy 256 binary bytes through two cat processes | 311,489 | 226,862 | 46 | 31 |
| Three-command script | 367,338 | 212,233 | 54 | 29 |

GBTop steady samples stayed at 54,079 instructions for the first two samples. The worker dispatched seven times in 180 idle frames in each build and seven versus eight times with a draft intact. Handoff timings agreed across SRAM profiles. Timing can vary with interrupt phase.

## Stack and scheduler

The active stack still reserves 256 bytes with a four-byte guard, six-byte timer allowance and 246-byte ordinary budget. The deep harness reached 218 bytes in both versions and moved 11,926 bytes each way. Adversarial PyBoy sampling changed from 222 to 216 bytes. Keep the higher historical observation when budgeting. Interrupt phase affects the sample. Several individual paths gained two bytes of stack usage, including ls /usr/bin (41 to 43) and sh go (58 to 60).

Context traffic per direction was unchanged for sdhello (37), procdemo (68), binary copy (304) and the script (172). The binary copy had three full and three empty waits. The service stress tests forced 65,373 timer interrupts. The mapped-service PyBoy run observed 23 interrupts with 21 renders. No preemption or additional permanent WRAM reservation was introduced.

## Qualification

The [endurance log](benchmarks/qualification-0.6.5.9.1.json) covers 12 complete cycles each on 32 and 128 KiB SRAM. Each cycle launched sh qa with the on-screen keyboard, completed eight rounds, exited to recovery and saved. A new emulator instance then booted from the battery image, ran sh check and exited. Across 48 boots the run recorded 192 rounds, 2,520 child entries and 7,104 pipe blocking events. Each profile retained its own identical end-of-cycle SHA-256 across 12 runs. Allocated blocks remained at 11 of 48 or 11 of 240. Tests also rejected incomplete, corrupted, wrong-geometry, truncated and active-session images.

The dense-directory regression fills all 112 writable slots and tests case, prefix collisions, wrong parents, removal and a final-slot override of sort. The code-generation regression tests all five JP conditions including unconditional jumps, both signed limits, out-of-range targets, call and data relocation and unchanged syscall literals. The independent source build matched the hook, 55 programs, both ROMs, four saves, symbols, layouts, manifest, resource report and hardware ZIP. The standard release suite also covers integrated diagnostics and fault injection. See [test results](TEST-RESULTS.txt).

The kit verifies stored evidence. Physical retention, flashcart mapping, cold-boot behavior, LCD and controls still need observations on the handheld before graphics.
