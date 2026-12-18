# Native process management (0.6.5.8.2)

Type gbtop in G-Shell. The monitor occupies one existing executable bank as a foreground child. It does not create synthetic workers; launch topworker & in G-Shell for a real workload. B returns to the shell without killing unrelated tasks.

PID, parent, state and basename are refreshed each sample. N new/ready, R running, S saved/runnable, B mailbox blocked, W waiting, L sleeping. Free rows display no stale name or ticks; selected previously used free slots display exit status. The saved launch path (up to 37 bytes, not necessarily canonical absolute path) spans two detail rows. START cycles sampled CPU share, ticks and dispatches; LEFT sorts by share; UP/DOWN selects. First, zero-tick or changed-generation samples do not inherit old counters. The bank map shows PID owner, R reserved and - free; free/workspace KiB measure physical pages, not launch eligibility.

## Launch
A without a kill confirmation opens the existing 37-byte line editor. Enter an exact executable path followed by optional space-separated arguments, e.g. /usr/bin/sdargs alpha beta; no quoting or PATH search. START submits; B+START or an empty line cancels. The monitor waits for the validated foreground child, then reports its exit code, missing path, or generic launch/wait failure. The scheduler accepts single-bank flag 0/1/3 GBX, rejects invalid or unsupported images, and never evicts leased or live banks. GBTop itself is now built without the argv startup wrapper to fit one bank; startup arguments to gbtop are ignored. Enter paths via the interactive launcher instead. While typing, the existing blocking input behavior applies; launched programs own the console until return. A non-yielding program cannot be interrupted by GBTop.

## Terminate
SELECT toggles confirmation for a kernel-authorized live target; A confirms. PID 1 and self are always protected. Root and direct parents retain prior authority. A direct child of PID 1 that owns the terminal may terminate sibling background jobs of PID 1 (no pending foreground wait). Background workers cannot kill siblings, and nonroot callers cannot kill parents. The kernel rechecks permission and the UI rechecks generation at confirmation. Exit 143 is retained for the owning parent. If no other slot is available, return to G-Shell and wait PID to collect it before relaunching; the monitor cannot overwrite another parent's unreaped status. Same-parent legacy reuse remains supported.

## Resources and limits
GBTop is 3765 bytes with 8-byte header; one 4 KiB task bank. Nine additional fixed WRAM bytes at C9E7–C9EF hold four 15-bit generations and unreaped mask. No new task slot, save format, jump-table entry or ROM size increase. G-Shell is byte-identical. Generation is local to a group, not a global lifetime identity. Native software is trusted, not hardware isolated.

Runtime shell restart and replacement outside the shell lifetime are not implemented. Exiting G-Shell still tears down its session. Next 0.6.5.8.3 implements a supervised shell transition; physical testing remains required before graphics.

## Maintenance 0.6.5.8.2.1

Names cached by generation; exact CPU percentages computed in seven binary steps; tick sums saturate at 32768 to reject overlong/ambiguous samples. A stale termination confirmation shows Target changed; A dismisses without launching. Input waits yield to runnable peers. GBTop 3888 bytes.
