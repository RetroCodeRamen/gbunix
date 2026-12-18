# G-Shell scripting and streams (0.6.5.9 plan)

Design only, not yet implemented. The ROM recovery shell has limited semicolon-delimited run support; G-Shell currently lacks script execution and real Unix-style pipes. Mailbox IPC is not a byte stream.

Target syntax:

    run /home/startup.sh
    echo hello | wc
    cat /home/log | grep error
    cat /home/input > /home/output
    wc < /home/input

## Implementation order

1. Finish dynamic memory ownership and supervision. Keep parser in independent G-Shell; share interactive and script syntax. Read script files incrementally, support newline/semicolon, comments, quoting, status, && and ||; enforce length/nesting limits and close descriptors on errors. Add variables, conditions and bounded loops subsequently. Do not auto-run untrusted scripts at boot.
2. Add per-process stdin/stdout endpoint binding, two bounded in-memory byte rings initially sized 128–256 bytes each, subject to memory audit. Never use display scrollback as transport. Pipe stages launch cooperatively before waiting; block on empty/full rings, wake on progress/close, last writer yields EOF, last reader yields broken-pipe error. Preserve binary NUL and line endings; no silent truncation or busy-spinning.
3. Route SDK standard streams through endpoints, preserve direct display APIs. Add stream-capable utilities and file redirection. Disallow incompatible fullscreen commands in pipes. Cleanup endpoints and restore terminal on exit, kill, load failure, abort. Explicit pipeline status. With four slots, root plus three stages maximum, less when jobs/leases occupy resources. Validate capacity before launch.
4. G-Shell is near its 4 KiB bank; refactor and audit code/data after allocator changes. Avoid moving shell parser into kernel. Do not claim multibank group-leader support until implemented/tested.

## Acceptance

Test persistent scripts, quoting, errors/status, recursion bounds, and cleanup; pipe producer larger than capacity, slow reader, binary zeroes, EOF, early close, task kill, spawn/resource failure, and persisted redirection. Actual PyBoy and hardware testing.

## Mandatory physical gate before 0.7

Test the integration release on real GBC/flashcart, with backed-up saves: supported 32/128 KiB SRAM geometry, cold boot/power cycling, recovery chords, shell replacement, history/scrollback, scripts/pipes/redirection, GBTop supervision, allocator and repeated reads/writes. Record hardware/mapper observations. Resolve material failures before graphics. No unknown flashcart firmware changes.

0.6.5.8.1: GBTop attachment is implemented; expanded process management and supervised shell transition remain prerequisites.

## 0.6.5.8.2
Launch generation, parent-owned status retention and expanded monitor management are implemented. Supervised shell transition remains before streams.
