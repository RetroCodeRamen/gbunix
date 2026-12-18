# Native process monitor (0.6.5.8.1)

Type gbtop in G-Shell. It occupies one existing task bank, has G-Shell as parent, and owns the terminal until exit. Launch topworker & first for a real workload. No synthetic jobs are spawned.

PID, parent, state and basename are refreshed each sample. N new/ready, R running, S saved/runnable, B mailbox blocked, W waiting, L sleeping. Free rows show no stale names or ticks; selected previously used free slots report exit status. List names use eight columns; selected detail uses up to eleven. Full paths remain in kernel metadata, accessible via proc_namechar.

START cycles sampled CPU share, ticks and dispatches; LEFT sorts by share; UP/DOWN selects; B returns. Percentages are approximate observed timer-tick shares, not preemptive CPU guarantees. Zero or first sample displays zero, and exited slots are excluded. Bank map shows PID owner, R reserved and - free. Workspace and free KiB are page-level. GBTop is 3703 bytes including 8-byte header; reserves one 4 KiB executable bank, no new fixed WRAM or slots. Sleep interval 12 ticks after render/poll.

SELECT then A confirms termination of kernel-authorized peers only (PID 1 or parent authority). Nested GBTop cannot kill its shell or siblings; self and PID 1 are protected. Closing GBTop preserves unrelated jobs; G-Shell exit still tears down its session. No arbitrary interruption of non-yielding tasks.

Flag-3 single-bank images join the current group through spawn_fg with existing validation. Flag-2 pairs and legacy flag-3 background spawn remain rejected. No new syscall, save format or scheduler reservation. With current policy no other task can spawn while GBTop owns the terminal and G-Shell waits. Full-path display, stronger generation identities, launching executables from the monitor, independent shell supervision and restart remain future slices. Physical hardware validation is required before graphics.
