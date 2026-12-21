"""Shared runtime addresses and console geometry, not an allocator.

Only cross-component fields audited in 0.6.5.3 are defined here.
Addresses are CPU addresses in fixed WRAM unless otherwise noted.
"""
STREAM_BASE = 0xcb88
STREAM_CACHE = 0xcba0
PIPE_BUFFER = 0xcbc0
INIT_SWITCH = 0xcb86  # request consumed after native_return
INIT_CHAIN = 0xcb87   # unattended launches since last root input
STACK_PROBE = 0xcb80  # two-byte SP capture without a push
STACK_LOW = 0xcb82
STACK_FAULT = 0xcb83
STACK_PARENT = 0xcb84
BREAK_HOLD = 0xcb85  # consecutive native timer samples with all four buttons
GROUP_ACTIVE = 0xc680
CURRENT_PID = 0xc681
BACKGROUND_ACTIVE = 0xc6d0
FOREGROUND_ATTACHED = 0xc6d1
NATIVE_ACTIVE = 0xcb69
RECOVERY_ACTIVE = 0xcb6e  # private trusted recovery entry, cleared on return/abort
# V11 M1b: per-process identity, generation, parent, wait, exit ownership,
# bank ownership and workspace leases live in the generated descriptor table
# (kernel/proctable.py). CURRENT_PID and TERMINAL_PID hold descriptor+1.
IDLE = 0xc9a4  # idle tick counter (two bytes)
SWITCH_TICKS = 0xc9a8  # observed timer IRQs pending at masked dispatch completion
TERMINAL_PID = 0xc9ac
SPAWN_MODE = 0xc9ad
# V11 M3b automatic backing policy (kernel/swap.py). The former FG_PENDING
# byte, unused since M1b (docs/M1B-PROCESS-TABLE.md section 3), inside the
# audited process-lifecycle region and cleared at every group start/teardown.
# bit 7: policy enabled (root opt-in), bit 6: restore pass pending,
# bit 5: auto-suspended images may exist, bits 0-3: last victim descriptor.
SWAP_POLICY = 0xc9ae
LAUNCH_ARGS = 0xc9b0
START_ARGS = 0xcc40     # standalone/root launch arguments (kernel/native.py ARGS)
INIT_CAPS = 0xc9d8
INIT_LAYOUT = 0xc9d9
INIT_REASON = 0xc9da
INIT_EXIT = 0xc9db
INIT_FD = 0xc9dc
INIT_LEN = 0xc9dd
INIT_READY = 0xc9de
CONSOLE_HEAD = 0xc9df
CONSOLE_SESSION = 0xc9e0
HIST_NEXT = 0xc9e1
HIST_COUNT = 0xc9e2
HIST_NAV = 0xc9e3
from kernel.proctable import HIST_BASE, HIST_DRAFT, REGIONS as PROCESS_REGIONS  # history in bank 7
SCREEN = 0xc100
SCROLL = 0xc400
COLS = 20
SCREEN_ROWS = 18
OUTPUT_ROWS = 32
VISIBLE_OUTPUT_ROWS = 7
COMMAND_MAX = 37

# Half-open ranges, deliberately limited to audited allocations.
REGIONS = (
    ("overlay transaction scratch", 0xc0a0, 0xc0ab),
    ("screen", SCREEN, SCREEN + COLS * SCREEN_ROWS),
    ("command output", SCROLL, SCROLL + COLS * OUTPUT_ROWS),
    ("process flags", GROUP_ACTIVE, CURRENT_PID + 1),
    ("background flags", BACKGROUND_ACTIVE, FOREGROUND_ATTACHED + 1),
    ("native active", NATIVE_ACTIVE, NATIVE_ACTIVE + 1),
    ("trusted recovery entry", RECOVERY_ACTIVE, RECOVERY_ACTIVE + 1),
    ("idle ticks", IDLE, IDLE + 2),
    ("switch ticks", SWITCH_TICKS, SWITCH_TICKS + 2),
    ("process lifecycle", TERMINAL_PID, LAUNCH_ARGS + 38),
    ("init status", INIT_CAPS, INIT_READY + 1),
    ("console session", CONSOLE_HEAD, HIST_NAV + 1),
    ("stack checks", STACK_PROBE, STACK_PARENT + 1),
    ("emergency chord", BREAK_HOLD, BREAK_HOLD + 1),
    ("init handoff", INIT_SWITCH, INIT_CHAIN + 1),
    ("stream routes", STREAM_BASE, STREAM_BASE+19),
    ("stream input cache", STREAM_CACHE, STREAM_CACHE+32),
    ("pipe ring", PIPE_BUFFER, PIPE_BUFFER+64),
    ("stack guard", 0xcf00, 0xcf04),
    ("active stack", 0xcf04, 0xd000),
) + PROCESS_REGIONS

def validate():
    for name, start, end in REGIONS:
        if not 0xc000 <= start < end <= 0xd000:
            raise ValueError(f"invalid fixed WRAM region: {name}")
    ordered = sorted(REGIONS, key=lambda r: r[1])
    for a, b in zip(ordered, ordered[1:]):
        if a[2] > b[1]:
            raise ValueError(f"overlapping regions: {a[0]} and {b[0]}")
