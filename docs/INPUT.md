# Foreground input contract — 0.7.2.5

This milestone establishes the kernel-space/input baseline for the desktop pivot. Native
apps run independently in the foreground or cooperate as tasks. The handheld
producer, keyboard adapter and pointer path now use one frame sampler, not
three independently maintained edge histories. Future peripherals implement
this contract; they are not installed or simulated as present in this release.

## Keyboard first (owner decision, 2026-12-23)

TanuX input is keyboard first. The Game Boy buttons are the stand-in that
emulates a keyboard on a handheld (the on-screen keyboards and pickers),
not the reverse, and the Game Boy will get a hardware keyboard dock.
Programs that take text read typed characters first and fall back to their
on-screen picker or button scheme (contract C-012, C-042).

PC key mapping (contract C-012, *Owner*, revised 2026-12-23):

| PC key | Game Boy button | Notes |
|---|---|---|
| Enter | A | Select / confirm. In text entry it types a line end |
| Esc | B | Cancel / back |
| Backspace | B | Deletes the character before the cursor in text entry |
| Ctrl, pressed and released alone | Start | Menu |
| Alt, pressed and released alone | Select | |
| Arrows | D-pad | Up/Down are history at the G-Shell prompt |
| Ctrl+C | — | SIGINT only |
| Ctrl+D | B + Start | End of input / cancel |
| Ctrl+Alt+Del | — | Reboot (PC only, never a button) |
| Shift+PageUp / PageDown | — | Scrollback (PC only, never a button) |
| Tab, Space, letters, digits | — | Ordinary keys: Space types a space |

### Keyboard character call

`gbunix.h` declares one portable call both editions implement:

```c
int gb_key_char(void);  /* next typed character, or GB_KEY_NONE (-1) */
```

- It never waits. It returns `-1` when there is no keyboard or nothing was
  typed.
- Results are printable ASCII 32–126, `GB_KEY_ENTER` (13) and
  `GB_KEY_BACKSPACE` (8), the same codes as TEXT mode below. Tab, Esc,
  arrows, Ctrl or Alt alone and chords type nothing.
- With a keyboard, each typed key press also ends a waiting `gb_key()`,
  with that key's button bits from the table, or 0 for a key that has
  none. Call `gb_key_char()` right after `gb_key()`. If it returns a
  character, handle the character and ignore that press's button bits.
  Otherwise handle the buttons as before. Ignore a `gb_key()` result of 0.
- Text programs store Enter as a line feed (10). Backspace deletes the
  character before the cursor.

```c
key = gb_key();
ch = gb_key_char();
if (ch >= 0) { /* typed: insert ch, Enter = LF, Backspace = delete */ }
else { /* buttons: D-pad, A, B, Start, Select as before */ }
```

**Game Boy today.** There is no keyboard until the dock exists, so
`gb_key_char()` is the constant expression `-1` in `gbunix.h`. It makes no
system call and needs no kernel, ABI, GBX or save change; SDCC removes the
dead `ch >= 0` branch, so a program that tests it costs no bytes. Every
program behaves exactly as before. The dock step replaces the macro with a
real call and keeps the prototype.

**Users.** GBUI `gbui_text_type(ch)` (`lib/gbui_type.c`) applies one result
to the text area: Notes calls it before the picker. The editor `edit`
inserts typed characters at the cursor.

**Line prompts (contract C-042b).** For whole-line input the keyboard
path is the console readline `gb_console_readline`, not a loop in the
app. A typed character goes into the line first (printable appends, up to
37; Backspace deletes the last character; Enter submits). The on-screen
keyboard is the fallback, and the chords and history keys are unchanged.
`gbui_prompt`, the G-Shell line, `gbtop`'s launch prompt and recovery all
use it, so they get typed characters without app code. Do not wrap the
readline in your own `gb_key()` / `gb_key_char()` loop: without a
keyboard, that loop takes a press before the prompt opens. On the PC the
readline is the PC console's keyboard readline. On the Game Boy it reads
the joypad translator (TEXT mode below). The dock adds its keyboard
producer (source 2) to that translator in the kernel, so there is no
app, prompt or ABI change.

## Native SDK

Use [input.h](../c_sdk/sdcc/input.h) with SDCC call(0). The input ABI remains
GBX 4; binaries using the new slots need the matching kernel.

```c
#include "input.h"
#include "process.h"
static gb_input_event e; /* exactly 10 bytes in application WRAM */
int main(void) {
    for (;;) {
        if (gb_input_read(GB_INPUT_PAD, &e) < 0) return 1;
        if (e.pressed & GB_B) break;
        yield();
    }
    return 0;
}
```

Call 3129 reads one frame event into a completely writable D000–DFFF
range. The event is not an asynchronously written buffer. The caller selects:

| Mode | What is delivered |
|---|---|
| PAD (0) | Physical button masks: held, newly pressed, newly released. |
| POINTER (1) | The same sample, logical primary/secondary/menu buttons and the actual visible hotspot. Requires the graphics map and tile 255 in VRAM bank 1. |
| TEXT (2) | The same sample and at most one normalized ASCII/control key. Navigation changes the keyboard selection/page without producing text. |

Field order in memory (all unsigned bytes): source, held, pressed, released,
key, x, y, buttons, button_down, button_up.

Source 1 is joypad. Sources 2 (external keyboard) and 3 (external pointer)
are reserved for Dock producers. Nothing claims they are ready when absent.
Unrelated fields are zero. In pointer mode the app requests a pixel position
in x/y; the call presents it at the next safe frame and reports that same
visible location. Logical button masks are primary 16, secondary 32 and menu
128, mapped from the handheld A, B and Start. External producers will also
use these logical values rather than exposing transport-specific codes.
The reusable [mouse.h](../c_sdk/sdcc/mouse.h) handles D-pad direction,
acceleration, diagonal motion, clamping, and the visible-hotspot click rule
in userspace. It uses a singleton cursor per native executable. Desk
consumes these events, not an independently computed raw edge.

Call 312C draws the selected virtual keyboard in existing terminal rows
11–15 and refreshes the text display. It intentionally does not overwrite
the caller's other text cells. A native editor can display that grid
whenever its own interface requires it, then use TEXT mode. G-Shell's
existing readline uses the same normalized key translator, including:
printable ASCII, Enter (13), Backspace (8), Cancel/EOF (27), scroll up/down
(128/129), history up/down (130/131). The standard D-pad, A, B, Select,
Start and existing chords are unchanged. A fresh directional/page press
does not repeat an already held character. Cursor-only changes yield
key=0; refresh the grid on navigation. Existing gb_key, poll_key and
gb_pointer APIs remain usable and sample the same edge history.

## Ownership, timing and scope

Only the terminal owner may sample or present input. Validation rejects
invalid mode, destination, LCD-off state, and invalid graphics/coordinates
before consuming a sample or writing an event/OAM. Ownership changes
snapshot currently held physical buttons so a press does not become a new
click in the child or returning parent. A release followed by another
press is needed. Session restart and recovery use the same reset.
Blocking line input and gb_key wait for fresh input/release and yield to
runnable peers when idle. Nonblocking-in-button terms, gb_input_read
waits for a frame boundary; clients must yield between polls when sharing
CPU. Pointer presentation protects only the short OAM store transaction.

This is a bounded **snapshot stream, not a queued interrupt stream**.
There is no overflow or queue allocation: a transition completed between
samples is coalesced/lost, and held state resynchronizes at the next poll.
There is no automatic character repeat; pointer acceleration is shared
user-space policy. Sample once per frame using one foreground consumer.
A blocking filesystem operation, long draw or non-yielding native
program can miss brief presses or monopolize execution. Do not mix
legacy and new sample APIs within a frame expecting independent events.
A keyboard producer for Dock must normalize its own press/release,
logical text and repeat state; mouse transport must normalize absolute
coordinates and button changes. Disconnect and hotplug tests belong to
the actual Dock driver milestone, not a new generic input redesign.

No extra fixed WRAM is reserved. Existing C003/C004 hold the previous and
current button samples, and the former independent poll byte C696 is
unused. The event occupies ten application bytes, and the mouse helper
uses four additional bytes. The physical timer emergency chord remains
independent of the foreground stream, and the IRQ never dispatches or
writes an event. All input control and owner/mapper restoration paths
remain resident; keyboard data/drawing and bounded graphics uploads live
in the service bank. Native code is trusted, not MMU-isolated.

## Acceptance

The instruction harness exercises mode/ownership/pointer range rejection,
unchanged destination and sample state on errors, all three modes,
boundary DFFF, mixed held/fresh presses, release, handoff suppression,
legacy-wrapper interoperation, the virtual keyboard and OAM. An
independently compiled C client drives all three modes using actual
PyBoy joypad inputs on both cartridge profiles. Full graphics tests
exercise Desk, menus, child return, diagonal movement, coordinate clamps,
held clicks, real Paint save/reload and deliberate System → Exit to shell.
Physical screen, button timing and Dock peripheral qualification are
still required. Desktop work is now the priority. Fix demonstrated defects, extend input for real devices, and measure later kernel improvements as appropriate.
