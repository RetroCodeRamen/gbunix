# Persistent G-Shell console (0.6.5.7)

G-Shell enables a 32-row, 20-column circular output buffer using the existing 640 bytes at C400–C67F. Commands are echoed with "> " and output appends. Full rings evict the oldest row only when the next character needs space. The recovery interpreter retains per-command clearing.

## Controls

- B + Up/Down scrolls output one row; normal input returns to the tail.
- Select + Up/Down recalls older/newer commands, restoring the unfinished draft when returning past the latest.
- B deletes the last character; A appends a keyboard character; Start submits. Select alone changes keyboard page; B + Start exits via EOF.
- clear clears output but not history; exit returns to recovery.
- History retains 32 nonempty submitted lines of up to 37 characters. Duplicates are allowed. Editing is suffix/backspace editing, not a full cursor editor.
- Output and history persist during the shell session, not across reboot. Child stdin and ordinary getchar/fgets are excluded from root history.

## Resources and ABI

Five fixed-WRAM bytes C9DF–C9E3 hold ring/session/history metadata. Existing context bank 6 holds 1216 history bytes at D700–DBBF and 38 draft bytes at DBC0–DBE5. No new bank is reserved. The boot-only 1024-byte font moves to an aligned ROM archive tail; boot maps it with LCD and interrupts off, then restores bank 1. RFS1 index and file format are unchanged; ROM remains 256 KiB.

SDCC call(0), gb_console_session(unsigned int enable) at 30F3 accepts 0/1 and returns 0/-1. Active native group root owning terminal only. Resets output and history metadata. gb_console_reset clears output alone; readline retains the 38-byte buffer and EOF semantics. Session ends on loader return. GBX header 4 and GBUFS 10 unchanged.

## Tests

Instruction tests cover 100 rows, wrapping, eviction, viewport, 40 commands, history bounds and draft, context isolation and child/stream exclusion. PyBoy drives actual history and scroll chords, suffix editing, clear and recovery. Physical validation is mandatory before graphics.

0.6.5.8.1: GBTop foreground return and palette restoration are regression-tested. No session layout changes.

## Console size and G-Shell cat (0.7.5 step, contract C-039)

`gb_console_size(what)` in `gbunix.h` answers the console size (contract C-021): `GB_CONSOLE_COLS` 20, `GB_CONSOLE_ROWS` 18 and `GB_CONSOLE_KEPT` 32 (rows this ring keeps). The GBC console is fixed, so it is a constant expression, not a system call; ABI, kernel and ring layout are unchanged. The PC shim answers from its own console.

The `cat` built-in no longer cuts output at 608 bytes. When `/usr/bin/cat` resolves, G-Shell writes `-v ` into the three line bytes before the argument (they held the `cat` name) and launches `/usr/bin/cat -v FILE` in the foreground, as for any program. `-v` is cat's display mode: non-printable bytes except line feed become `.`, a refused open prints `open failed` (exit 2), and console output ends with a line feed, matching the old built-in for short files. The ring keeps the last 32 rows; B+Up reaches the start of a file only while it is within them (C-032b). If `/usr/bin/cat` is missing (for example after `rm /usr/bin/cat`), a recovery fallback in G-Shell reads byte by byte up to `gb_console_size(GB_CONSOLE_COLS) * gb_console_size(GB_CONSOLE_KEPT)` bytes (640) and prints `Output limit` only when at least one more byte exists. Expressions with `|`, `<` or `>` still go to `sh` and copy exact bytes. Test: `tests/test_gsh_cat_pyboy.py` (both profiles).
