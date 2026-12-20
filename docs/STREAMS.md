# Native scripts and streams in v0.6.5.9

## Try it

Run these in G-Shell. The sample save includes sample.txt, repeat.txt and demo.sh. The last example works on a blank writable save.

    sh demo.sh
    cat sample.txt | grep alpha
    sort repeat.txt | uniq > unique.txt
    wc < unique.txt
    ls /home > files.txt
    echo finished >> log.txt
    echo hello world | wc

The final command prints 1 2 12. Echo adds a newline. A pipe transmits bytes including zero, FF and newlines unchanged. The standalone cat utility adds no newline. The interactive cat built-in keeps its bounded, sanitized terminal display.

## Language

An expression contains one command or two commands separated by one vertical bar. At most one input file follows < on the left stage. At most one output file follows > or >> on the final stage. Operators can touch words. Use spaces between arguments. The ordinary 37-byte input limit applies to the whole expression. Redirection paths must be single tokens. The runner accepts neither background expressions nor a second pipe. There is no quoting, escaping, variable expansion, globbing, subshell, detached pipeline or independent stderr route. Current SDK character output for descriptors 1 and 2 shares one route.

Run sh FILE to read a script. Use one printable ASCII command per line. Lines have a 37-byte limit including any CR before LF. A final line without LF works. Blank lines and lines starting with # after leading spaces are ignored. A line containing exit ends the script successfully. Commands run in order and stop on the first nonzero result. The runner supports cd and mkdir directly without redirection. Directory changes are local to the runner. Put redirection on individual commands inside a script. Nested sh stages are rejected. The ROM recovery command run retains its older, separate syntax.

Use status after a pipeline to inspect its result. A nonzero downstream result takes priority. Otherwise an upstream failure propagates, except for the expected broken pipe when a successful consumer stops early. A syntax or launch failure returns 2. A non-cooperative executable can still hang. Use bounded inputs, especially with device files.

### File safety

The runner validates syntax, opens explicit input and loads the selected images before opening the output. Commands cannot start between these operations under cooperative scheduling. A failed second spawn is cancelled and reaped. Before truncation, the runner rejects output aliases of the script, command images, explicit input and existing path arguments by VFS ID. This check is conservative and may reject literal arguments that match the output file. It cannot discover files a program opens dynamically.

A single > creates or truncates the target before program entry. A double >> starts at the current end once. Neither is a transaction. An error after setup, a concurrent modification or power loss can leave partial output. Avoid concurrent appenders and use the bounded replacement API for atomic small-file saves. Keep backups.

## Architecture

The kernel contains no command parser for this feature. G-Shell forwards expressions through spawn_fg to /usr/bin/sh, a separately linked group leader. sh FILE normally uses the same executable. Since 0.7.2, bare external commands (including an explicitly typed sh) search /usr/local/bin then /usr/bin; automatically forwarded pipeline syntax still uses explicit /usr/bin/sh. Existing legacy shadows remain visible. The runner copies launch arguments before any nested spawn. It stages the producer as a non-terminal child and the consumer as its foreground child. In M2d, spawn_stage reserves each native image and PID without making it runnable; stream_bind publishes both only after the descriptors are validated. This closes the race where a timer dispatch could run an unbound child. Ordinary spawn calls remain immediately runnable. A failed setup must kill and reap its staged children; waitpid refuses a still-staged child. Both are ordinary native programs. Their registers, stacks, arguments, file tables and working directories follow the existing process model.

| Slot in a normal interactive pipeline | Role |
|---|---|
| 1 | G-Shell, waiting for the runner |
| 2 | sh, waiting for the final command |
| 3 | Producer, allowed to block on a full ring |
| 4 | Consumer and terminal owner, allowed to block on an empty ring |

This is the maximum interactive pipeline width on the four-slot kernel. A background task or leased executable bank may prevent a launch. The normal G-Shell prompt, simple built-ins, jobs and ordinary foreground launches keep their existing paths. A standalone sh launched by the ROM shell is itself PID 1.

The kernel maintains one 64-byte ring at CBC0–CBFF. When full, a writer retains the pending byte on its own checked stack and enters state 11. An empty reader with a live writer enters state 10. Both appear as blocked to monitors. A transfer wakes only the matching opposite waiter. Exit and kill detach endpoints before PID reuse. Readers drain remaining bytes before EOF. A subsequent write without a reader terminates the writer with status 141. No SRAM file holds a pipe payload. An explicit redirection uses ordinary file storage.

A stream wait enters the normal checked scheduler. It never crosses a filesystem operation, bank-15 call, ROMFS mapping or terminal hook. Timer interrupts account and wake sleepers as before. Kernel stream state and saved descriptor copies occupy CB88–CB9A, and a 32-byte redirected read cache occupies CBA0–CBBF. These fixed allocations total 115 bytes including the ring. No process slot or switchable WRAM page is reserved permanently.

## ABI and utilities

See the [ABI](ABI.md) and [SDK](../c_sdk/README.md). The kernel adds four entries after 30FC. Existing entry addresses stay fixed. The extension start moves from 3100 to 3140, leaving room for 17 more three-byte jumps. The directory iterator returns a single visible name before userspace writes it. This avoids yielding in the middle of filesystem enumeration.

The six new factory executables are sh, cat, echo, ls, pwd and sort. Existing factory IDs precede the appended names. The wc, grep, head and uniq utilities accept standard input when no filename is supplied. Plain uniq consumes adjacent lines. Its option forms still expect a filename. Matching sdwc and sduniq variants are included. Sort accepts one file or standard input, retains duplicates, compares unsigned bytes and normalizes LF endings. It rejects NUL, more than 96 lines, lines over 128 bytes and more than 1,536 bytes including one terminator per line. Other utilities retain their documented individual limits.

Physical GBC and flashcart testing remains pending. See [measured results](STREAM-RESULTS.md).
