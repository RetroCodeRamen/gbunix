# GB/UNIX v0.6.5.9 engineering report

See the [guide](STREAMS.md) for examples, semantics and limits. The baseline is v0.6.5.8.3 at 087ecdf8338097b04b614b8d0c0f8aa8de9aa038. The raw data lives under [benchmarks](benchmarks/), with the maintenance-0.6.5.9 prefix.

## Why the design changed

G-Shell had 3,959 bytes of executable in a one-bank model. Its built-in cat filtered binary data and the terminal discarded old rows. The existing mailbox could carry a byte but offered no ordered stream with backpressure and an end-of-file signal. G-Shell now uses raw reads for display and delegates expressions to sh. The kernel supplies routing, scheduling and endpoint lifetime. External cat preserves bytes.

A producer launched alone can fill a finite buffer before its consumer exists. The launcher starts both tasks and binds their endpoints before waiting. A failed second launch reaps the first. Waiting tasks resume on data, space or closure. PID cleanup removes endpoints before reuse. Checking syntax, source and destination identities and executable availability before opening the output prevents common accidental truncations. Arbitrary file use inside a program remains outside that check.

## Resources

| Measurement | 0.6.5.8.3 | 0.6.5.9 |
|---|---:|---:|
| ROM / WRAM in KiB | 256 / 32 | 256 / 32 |
| Free fixed ROM bytes | 1,503 | 1,321 |
| Free mapped resident bytes | 2,998 | 2,060 |
| Combined resident free | 4,501 | 3,381 |
| Bank 15 free | 12,858 | 12,860 |
| RFS1 payload bytes | 108,896 | 112,677 |
| RFS1 index bytes | 988 | 1,108 |
| Fixed WRAM for streams | 0 | 115 |
| Slots / maximum group workspace in KiB | 4 / 16 | 4 / 16 |
| Syscall entries / applications | 85 / 49 | 89 / 55 |
| GBX / GBUFS versions | 4 / 10 | 4 / 10 |
| G-Shell bytes including header | 3,959 | 2,931 |
| GBTop / editor / hwtest bytes | 4,016 / 3,838 / 3,931 | 4,016 / 3,838 / 3,931 |
| wc / grep / head / uniq bytes | 3,055 / 2,663 / 3,243 / 4,035 | 3,144 / 2,752 / 3,338 / 4,045 |

New GBX sizes in bytes are sh 2,535, cat 481, echo 133, ls 226, pwd 354 and sort 758. Running both G-Shell and sh occupies two process slots. The stream metadata, cache and ring use 19, 32 and 64 fixed bytes respectively.

## Matched benchmarks

Instruction counts come from the SM83 harness. PyBoy columns give median frame counts. G-Shell commands used five submissions each. See the instructions, frames, editor, replace, recovery and handoff JSON files. Restart uses the previous release's recorded handoff run as baseline.

| Operation | Old instructions | New instructions | Old frames | New frames |
|---|---:|---:|---:|---:|
| Boot to input | — | — | 91 | 89 |
| restart | 129,998 | 116,386 | 21 | 19 |
| restart /usr/bin/gsh | 122,979 | 109,627 | 20 | 18 |
| pwd | 8,466 | 8,588 | 4 | 4 |
| echo hello world | 10,228 | 10,693 | 4 | 4 |
| ls /home | 14,627 | 14,837 | 5 | 5 |
| cat sample.txt | 18,211 | 18,260 | 5 | 5 |
| sdhello from G-Shell | 55,126 | 55,536 | 11 | 11 |
| sdargs alpha beta | 65,192 | 65,910 | 12 | 12 |
| Missing command | 44,186 | 47,159 | 9 | 10 |
| ls /usr/bin | 253,478 | 281,876 | 41 | 45 |
| GBTop first draw | 142,118 | 142,311 | 22 | 22 |
| Recovery procdemo | 115,475 | 116,231 | 18 | 18 |
| Editor save | 171,601 | 171,597 | — | — |
| Replacement workload, 199 bytes | 248,325 | 248,321 | 7 | 7 |

The larger directory has six more programs to enumerate. A failed lookup also takes longer. Both builds dispatched the worker seven times in 180 idle frames and seven times with a draft intact. Context bytes written and read stayed at 37 each for sdhello, 68 each for procdemo and 30 each on the first steady GBTop sample.

## Stream costs

These commands first work in this release. The comparison uses the initial unbuffered development build with 54 applications and the final build with 55. It measures the combined changes, including directory growth. Each frame count is a single PyBoy run from START to root input. The final implementation batches redirected reads in 32-byte blocks and cat file writes in 64-byte blocks.

| Workload | Initial instructions | Final instructions | Initial frames | Final frames | Final context bytes each way | Full / empty waits |
|---|---:|---:|---:|---:|---:|---:|
| echo ok into wc | 231,487 | 233,875 | 35 | 35 | 82 | 0 / 0 |
| cat rows into grep two | 303,234 | 309,108 | 44 | 45 | 149 | 1 / 1 |
| wc with redirected input | 470,790 | 248,371 | 62 | 36 | 82 | 0 / 0 |
| 256 bytes through cat into cat and a file | 1,392,207 | 311,489 | 168 | 46 | 304 | 3 / 3 |
| Three-command script | 403,135 | 367,338 | 59 | 54 | 172 | 0 / 0 |

The 256-byte copy costs 38 more snapshot bytes per direction than the initial implementation. It saves 122 frames. The short grep workload costs one additional frame. No timing here comes from a physical handheld.

## Validation and reproducibility

The baseline passed 64 modules. The release passed all 66, including test_streams and test_streams_pyboy. The two ROM profiles each produced six observable stream waits while copying all 256 byte values via real joypad commands. Tests inspected persisted SRAM and exercised CRLF, no final newline, script failure, alias prevention, missing executables, full slots, blocked peer termination, invalid binding, EOF, status 141 and PID reuse. The harness also round-tripped a 274-byte binary payload. On both sample saves sh demo.sh printed the two alpha lines and 4 8 45. Sorting repeat.txt through uniq produced a file with 2 lines, 2 words and 11 bytes.

Additional boundary checks accepted a 128-byte line, 96 lines occupying 1,536 bytes, and unsigned high bytes. Sort returned 2 for NUL, 129-byte lines, 97 lines and excess data. The integrated PyBoy diagnostic passed 11 automatic and two simulated interactive checks. The durability suite covered 1,787 save cuts, 899 replay cuts and 36 full boots.

The stack reservation stays at 256 bytes with four guard bytes and six interrupt bytes. Deep sleep/yield peaked at 218 bytes and moved 11,926 snapshot bytes each way. PyBoy sampled 222 bytes, leaving 24 of the 246 ordinary bytes. The five stream workloads sampled 55–58 bytes. The service suite forced 65,373 timer interrupts across mapper, replacement and console paths. PyBoy observed 41 interrupts during mapped services. These samples cannot prove a worst-case bound.

A separate empty output tree rebuilt the examples, hook, SDK applications and SDCC programs from source, then produced both ROMs and sample saves. All 55 programs and the hook matched byte for byte, as did the ROMs, saves, symbol file, layouts, manifest and resource report. tools.verify_reference checked the 89 jumps and all 55 catalog records. See [known limitations](KNOWN-ISSUES.md) and the [physical test checklist](SHELL-SCRIPTING.md).
