# Utility provenance and differences

The FUZIX reference sources were inspected at the following URLs. Direct repository downloads were unavailable; the two substantive adaptations below are rewritten for the constrained runtime, not verbatim builds of upstream files. No FUZIX kernel or full FUZIX libc is included.

- **wc** — based on the public-domain implementation by David L. Messer (1986-02-10), heavily modified by Andy Tanenbaum, as published in [FUZIX Applications/util/wc.c](https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/wc.c). This adaptation retains line/word/byte counting, including upstream form-feed line handling, uses chunked numeric-descriptor reads, counts a final unterminated word, and handles one explicit file. No flags, stdin, aggregate totals, or formatted output width.
- **cmp** — based on [FUZIX Applications/util/cmp.c](https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/cmp.c), Copyright (c) 1993 by David I. Bell. Permission is granted to use, distribute, or modify this source, provided that this copyright notice remains intact. Adaptation retains buffered comparison, size/content distinction and zero-based difference offsets, with smaller buffers and no stat/inode optimization. Exit 0 equal, 1 different, 2 error. Different lengths are reported when the common prefix matches.
- **head** — new GB/UNIX C implementation, not a FUZIX source port. `head [-N] FILE`, default 10 lines. No stdin, multiple files, or `-n N` syntax.
- **grep** — new GB/UNIX C implementation, literal case-sensitive search (not regular expressions). `grep TEXT FILE`; line limit 128 bytes; embedded NUL rejected. Exit 0 match, 1 no match, 2 error. No options or stdin.
- **true/false** — trivial equivalent implementations of the FUZIX utilities; exit 0/1 respectively.

Reference: https://github.com/EtchedPixels/FUZIX (project has since moved to Codeberg). All modifications and source files are in `ports/`.

### 0.4.1 additions

- `basename` and `dirname`: original GB/UNIX C implementations informed by FUZIX utility behavior ([basename](https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/basename.c), [dirname](https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/dirname.c)). Not verbatim upstream code or new authentic source ports. Support simple path arguments, trailing slash handling, and optional suffix for basename; no flags or multiple paths.
- `capture`: original console-to-file utility, `capture FILE` truncates then reads lines until B+Start EOF.
- `readline`, `streamdemo`, `fmtdemo`: original native C examples of interactive stdin, standard-style file streams and literal formatting.

### 0.4.3 additions
- `uniq`: adaptation of the public-domain two-line-buffer algorithm by John Woods (02/08/86), published in [FUZIX Applications/util/uniq.c](https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/uniq.c). The new implementation uses bounded 129-byte buffers and numeric descriptor reads, supports one of -c/-d/-u, requires an explicit file, rejects binary and overlong lines, and handles an unterminated last line. Not an unmodified upstream build.
- `tail`, `strings`: original GB/UNIX C utilities, not upstream source ports.
