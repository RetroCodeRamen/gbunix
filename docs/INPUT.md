# Foreground input contract — 0.7.2.5

This is the final dedicated kernel-space/input consolidation milestone. Native
apps run independently in the foreground or cooperate as tasks. The handheld
producer, keyboard adapter and pointer path now use one frame sampler, not
three independently maintained edge histories. Future peripherals implement
this contract; they are not installed or simulated as present in this release.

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
still required. No further dedicated kernel-space/input architecture pass
is planned; fix demonstrated defects, extend for real new devices, and
measure any later feature-driven optimization in its own feature slice.
