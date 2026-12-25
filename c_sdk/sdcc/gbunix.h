#ifndef GBUNIX_SDCC_H
#define GBUNIX_SDCC_H
/* SDCC SM83 bridge, --sdcccall 0 is mandatory. The three console bridges
 * live in the SDK startup module (crt0.s) and are ordinary linker symbols,
 * so every caller is relocatable (GBX5). */
void gb_puts(const char *s);
void gb_putc(unsigned int c);
int gb_getchar(void);
/* Full-screen terminal subset; all coordinates zero based. */
#define gb_clear ((void (*)(void))0x3054u)
#define gb_cell ((int (*)(unsigned int,unsigned int,unsigned int))0x3057u)
#define gb_refresh ((void (*)(void))0x305au)
#define gb_key ((int (*)(void))0x305du)
#define GB_RIGHT 1
#define GB_LEFT 2
#define GB_UP 4
#define GB_DOWN 8
#define GB_A 16
#define GB_B 32
#define GB_SELECT 64
#define GB_START 128
/* C-042 keyboard character input (keyboard first, C-012).
 * int gb_key_char(void): the next typed character, without waiting:
 * printable 32..126, GB_KEY_ENTER or GB_KEY_BACKSPACE (input.h TEXT codes);
 * GB_KEY_NONE (-1) when there is no keyboard or nothing was typed. Read it
 * right after gb_key(): a character replaces that press's button bits, and
 * a gb_key() of 0 (a typed key with no button) means no button. The Game
 * Boy has no keyboard until the dock, so this is the constant -1: no system
 * call, and SDCC drops the dead branch. The PC shim returns real keys. */
#define GB_KEY_NONE (-1)
#define GB_KEY_ENTER 13
#define GB_KEY_BACKSPACE 8
#define gb_key_char() (-1)
#define GB_REVERSE 128
#define gb_rowcolor ((int (*)(unsigned int,unsigned int))0x30abu)
#define gb_cellcolor ((int (*)(unsigned int,unsigned int,unsigned int))0x30b7u)
#define gb_rom_read ((int (*)(unsigned int,unsigned int,void *,unsigned int))0x30c0u)
/* Text console services; foreground terminal owner only. */
#define gb_console_pwd ((int (*)(void))0x30e1u)
#define gb_console_list ((int (*)(const char *))0x30e4u)
#define gb_console_reset ((int (*)(void))0x30e7u)
/* buf must hold GB_LINE_MAX+1 bytes; title max 20 cells; -1 on EOF/error. */
#define gb_console_readline ((int (*)(char *,const char *,unsigned int))0x30eau)
/* C-021 console size query: unsigned int gb_console_size(unsigned int what).
 * COLS = text columns, ROWS = screen text rows, KEPT = output rows the
 * console keeps for scrollback. The GBC console is fixed (20 x 18, a
 * 32-row G-Shell ring), so this is a constant expression with no system
 * call; the PC shim answers from its live console. */
#define GB_CONSOLE_COLS 0
#define GB_CONSOLE_ROWS 1
#define GB_CONSOLE_KEPT 2
#define gb_console_size(what) ((what)==GB_CONSOLE_COLS?20u:(what)==GB_CONSOLE_ROWS?18u:32u)
/* Successful session changes never return. Only PID 1 may replace.
 * A waiting root's direct foreground child may also request restart. */
#define gb_init_switch ((int (*)(unsigned int,const char *))0x30fcu)
#define INIT_CAN_RESTART 0
#define INIT_RESTART 1
#define INIT_REPLACE 2
#define INIT_RECOVER 3
#define INIT_REQUESTED_RECOVERY 9
#define INIT_RESTART_LIMIT 10
/* C-055 machine power, for the shared reboot.c and shutdown.c (C-026d).
 * int gb_power(unsigned int what), what = GB_POWER_REBOOT or GB_POWER_OFF:
 * write everything the system still holds in RAM to storage, then reset or
 * power off the machine. Success does not return. It returns 0 when storage
 * is written but the machine cannot reset or power off by itself (the caller
 * then restarts through init, or says it is safe to switch off), and -1 when
 * storage could not be written or the caller is not allowed (C-055b; the
 * PC's EPERM case). The Game Boy writes battery SRAM as each
 * write happens and has no software reset or power-off, so this is the
 * constant 0: no system call, and SDCC drops the dead branch. The PC shim
 * runs its kernel shutdown path (C-020, C-036b). */
#define GB_POWER_REBOOT 1
#define GB_POWER_OFF 2
#define gb_power(what) (0)
/* C-055: 1 if reboot.c needs the word yes, 0 if plain reboot is enough.
 * The Game Boy asks (C-026); the PC header defines 0 (owner). */
#define GB_REBOOT_CONFIRM 1
/* Boot supervisor status (read-only, no task slot). */
#define gb_init_info ((int (*)(unsigned int))0x30edu)
#define INIT_CAPS 0
#define INIT_LAYOUT 1
#define INIT_REASON 2
#define INIT_EXIT 3
#define INIT_READY 4
#define gb_init_ready ((int (*)(void))0x30f0u)
#define INIT_DOCK_READY 1
#define INIT_KEYBOARD_READY 2
#define INIT_MOUSE_READY 4
#define INIT_STORAGE_READY 8
#define INIT_NETWORK_READY 16
#define INIT_HANDHELD 0
#define INIT_EXTERNAL 1
#define INIT_LAUNCHING 1
#define INIT_RUNNING 2
#define INIT_MANUAL_RECOVERY 3
#define INIT_CONFIG_RECOVERY 4
#define INIT_BAD_CONFIG 5
#define INIT_SHELL_FAILED 6
#define INIT_SHELL_RETURNED 7
#define INIT_SAFE_RECOVERY 8
/* Enable root console session, ring output and 32-entry history. */
#define gb_console_session ((int (*)(unsigned int))0x30f3u)
/* Startup contract: copy this process's own launch name or raw argument
 * text into a 38-byte buffer that lies wholly in the application arena
 * (D000-DFFF, so static storage, never an SDCC stack local). Returns the
 * length 0..37, NUL written; -1 for a bad selector or buffer, nothing
 * written. The source is stable for the process lifetime: it does not
 * change when siblings are spawned or the process yields. */
#define gb_startup_arg ((int (*)(unsigned int,char *))0x312fu)
#define GB_START_NAME 0
#define GB_START_ARGS 1
#define GB_START_MAX 37
/* C-044, C-056: longest absolute path a shared program accepts; a buffer is
 * GB_PATH_MAX+1. Paths travel as launch arguments, so it equals GB_START_MAX.
 * Shared source uses the name, never 37 or 38. An edition may raise it, to
 * at most 254 (8-bit string lengths); see docs/contract/SHARED-LIMITS.md. */
#define GB_PATH_MAX GB_START_MAX
/* The other C-056 limits. Same rule: shared source uses the names, an
 * edition chooses the values. Rules between them are in SHARED-LIMITS.md. */
/* Longest readline or script line; a buffer is GB_LINE_MAX+1. */
#define GB_LINE_MAX 37
/* Longest file name, a plain number (it goes into a label). A name buffer
 * is GB_NAME_MAX+1, a dir_next entry GB_NAME_MAX+2 ('/' and NUL). */
#define GB_NAME_MAX 11
/* Most argv entries, program name included; the array is +1 for the NULL. */
#define GB_ARG_MAX 20
/* Largest file edit and Notes open, at most 219: edit has 220 text cells,
 * one of them for the cursor. */
#define GB_TEXT_MAX 200
/* Longest line in grep, uniq and sort. c_sdk/include/unistd.h repeats it
 * for the host-C programs. */
#define GB_TEXT_LINE_MAX 128
/* Most text bytes and lines sort holds. */
#define SORT_BYTES_MAX 1536
#define SORT_LINES_MAX 96
/* Most names ls puts in columns. */
#define LS_MAX 128
/* Most bytes the Files copy program copies. */
#define GB_COPY_MAX 65520u
/* Most piped or typed bytes pg holds; -DPG_STDIN_MAX=n also sets it. */
#ifndef PG_STDIN_MAX
#define PG_STDIN_MAX 2048
#endif
#endif
