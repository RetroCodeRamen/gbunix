"""V11 M4a: generation-checked signals with explicit default actions.

No handler is ever called by the kernel: there is no IRQ or scheduler
callback into application code, no new stack frame and no change to the
fixed ISR. A signal either takes its default action at once (termination
through the ordinary lifecycle, exactly like proc_kill_gen) or, if the
target asked to catch it, is recorded as a pending bit that the target
polls at a point of its own choosing.

ABI slot 313B, int proc_signal(pid, generation, sig):

* pid > 0: send ``sig`` to the process whose PID *and* 15-bit generation
  match the same descriptor (one synchronous check, no scheduling point
  between lookup and action). Errors, checked in this order:
  -1 EINVAL (no task group, unknown signal), -2 ESRCH (no held PID with
  that generation), -4 EXITED (identity still held as a zombie or
  finished job: nothing is delivered), -3 EPERM (the existing kill policy,
  kill_check: never PID 1, never the caller, parents over children, root
  over all, terminal-owning child of root over idle sibling jobs).
* Signals and default actions (status is what waitpid / PROC_EXIT report):

  =========  ====  ==========  ==================================
  name       sig   catchable   default action
  =========  ====  ==========  ==================================
  (probe)    0     -           none: validate identity/authority
  SIGINT     2     yes         terminate, status 130
  SIGKILL    9     no          terminate, status 137
  SIGTERM    15    yes         terminate, status 143
  =========  ====  ==========  ==================================

* Catching (target's choice): if the target catches ``sig`` and it is not
  already pending, the pending bit is set and nothing else changes: the
  target keeps its state (running, ready, blocked, sleeping, waiting,
  staged or SRAM-suspended), its wait reason and its image. A catchable
  signal that arrives while the same signal is still pending takes its
  default action (escalation), so a catching program that stopped polling
  can always be ended by a second SIGINT/SIGTERM, and always by SIGKILL.
* pid == 0 operates on the caller:
  proc_signal(0, mask, 0x40) sets the catch mask (bit 0 SIGINT, bit 1
  SIGTERM; other bits EINVAL) and returns the previous mask;
  proc_signal(0, 0, 0x41) returns the pending mask and clears it.
  Pending bits are only cleared by that call (or the process's end).

Per-descriptor state is one byte SIGS[d] in WRAM bank 6 (kernel/proctable):
bits 0-1 pending (INT, TERM), bits 4-5 caught (INT, TERM). It is cleared
for every descriptor at group start and for the new descriptor at spawn
publication, so a reused descriptor never inherits a mask or a pending bit.

The Start+Select terminal interruption (M2e) is SIGINT to the terminal
owner: interrupt_service (scheduler only, IME off, after the outgoing
context is saved) now calls sig_chord, which applies the same rule.

Unchanged and documented: proc_kill / proc_kill_gen are forced termination
with status 143 and ignore catch masks (GBTop and the ROM shell use them);
kernel-originated endings are not signals and cannot be caught (orphaned
dynamic descendant 143, write to a closed pipe 141, lost backing 139,
group deadlock 125).
"""
from kernel.state import GROUP_ACTIVE, CURRENT_PID
from kernel import proctable as T
from kernel.proctable import NDESC, STATE, GEN, SIGS, SLEEP, S_SLEEP, S_READY

SIGINT, SIGKILL, SIGTERM = 2, 9, 15
STATUS = {SIGINT: 130, SIGKILL: 137, SIGTERM: 143}
P_INT, P_TERM = 1, 2               # pending bits and user mask bits
CAUGHT = 4                         # caught bits = mask << CAUGHT
OP_CATCH, OP_PENDING = 0x40, 0x41  # pid 0 operations on the caller
EINVAL, ESRCH, EPERM, EEXITED = 0xffff, 0xfffe, 0xfffd, 0xfffc
WAITING = 0x80                     # SIGS bit 7: blocked in sig_wait (ABI 6)
ERRORS = {'invalid': -1, 'no_such_process': -2, 'not_permitted': -3, 'exited': -4}
assert SIGS // 256 == (SIGS + NDESC - 1) // 256 and 0xd000 <= SIGS and SIGS + NDESC <= 0xe000


def bank6_enter(g):
    """Save SVBK on the stack and map bank 6. Clobbers A."""
    g['ldhget'](0x70); g['emit'](0xf5); g['ld'](6); g['ldhput'](0x70)


def bank6_leave(g):
    """Restore the SVBK saved by bank6_enter. Clobbers A and flags."""
    g['emit'](0xf1); g['ldhput'](0x70)


def build_signals_fixed(g):
    """Fixed ROM: the ABI entry and the scheduler's terminal-interrupt rule."""
    globals().update(g)
    # The bank-15 service validates and records; it returns A=0 and DE=result,
    # or A=status, B=target descriptor+1 and DE=0 for a default action, which
    # needs the resident lifecycle (bank 1) and runs here with IME off.
    label('sd_signal'); call('signal_op'); emit(0xb7, 0xc8)          # OR A; RET Z
    emit(0xf3); call('stop_child'); de(0); emit(0xfb); ret()
    # Scheduler only, IME off, B = terminal owner descriptor+1, live (checked
    # by interrupt_service). SIGINT: record it if caught and not pending,
    # otherwise the default action (status 130, as before M4a).
    label('sig_chord'); bank6_enter(g)
    emit(0x78, 0x3d); T.at(emit, SIGS); emit(0x7e, 0xe6, (P_INT << CAUGHT) | P_INT)
    cp(P_INT << CAUGHT); jnz('sig_chord_default')
    emit(0xcb, 0xc6)                                                  # SET 0,(HL)
    # ABI 6: a recorded signal wakes a sig_wait sleeper (bit 7, S_SLEEP).
    emit(0xcb, 0x7e); jz('sig_chord_out')                             # BIT 7,(HL)
    emit(0x78, 0x3d); T.at(emit, STATE); emit(0x7e); cp(S_SLEEP); jnz('sig_chord_out')
    emit(0x36, S_READY, 0x78, 0x3d); T.at(emit, SLEEP); emit(0x36, 0)  # awake => SLEEP 0
    label('sig_chord_out'); bank6_leave(g); ret()
    label('sig_chord_default'); bank6_leave(g); ld(STATUS[SIGINT]); jp('stop_child')


def build_sig_wait(g):
    """ABI 6 extended ID 108, resident: int sig_wait(int ticks).

    Reached through the numbered gate by JP, so the stack is a direct
    call's: [return][ticks]. Sleeps until a caught signal is pending or
    ``ticks`` (1..255) timer ticks pass. Returns the pending mask (1..3,
    not cleared; read it with sig_pending) or 0 on timeout; -1 outside a
    group, for ticks outside 1..255, or if the caller catches nothing.
    Blocking follows sd_sleep exactly (SLEEP count, S_SLEEP, yield_save);
    SIGS bit 7 marks the wait so signal_op and sig_chord wake it at once
    (READY, SLEEP 0). After every wake the pending bits are tested first, so
    a wake with nothing pending is the timeout. An M3 suspend/resume keeps
    S_SLEEP and the count. Each wake is a safe swap boundary (recv_wait)."""
    globals().update(g)
    def at(b): T.at(emit, b)
    label('sd_sig_wait'); get(GROUP_ACTIVE); emit(0xb7); jz('sd_fail')
    hl(2); emit(0x39, 0x2a, 0x47, 0x7e, 0xb7); jnz('sd_fail'); emit(0x78, 0xb7); jz('sd_fail')
    emit(0x16, 0xff, 0x0e, 0); call('sigw_op')                        # read
    emit(0xe6, P_INT << CAUGHT | P_TERM << CAUGHT); jz('sd_fail')      # catches nothing
    emit(0x48); get(CURRENT_PID); emit(0x3d, 0x47); at(SLEEP); emit(0x71)  # B = d, SLEEP[d] = ticks
    # B survives swap_boundary and yield_save (both preserve BC/DE/HL).
    label('sigw_loop'); call('swap_boundary'); emit(0xf3)
    emit(0x16, 0xff, 0x0e, 0); call('sigw_op'); emit(0xe6, P_INT | P_TERM); jnz('sigw_done')
    emit(0x78); at(SLEEP); emit(0x7e, 0xb7); jz('sigw_done')          # timed out: A = 0
    emit(0x0e, WAITING); call('sigw_op')                               # mark the wait
    emit(0x78); at(STATE); emit(0x36, S_SLEEP); call('yield_save'); jp('sigw_loop')
    label('sigw_done'); emit(0x4f, 0x16, 0xff ^ WAITING, 0xc5, 0x0e, 0); call('sigw_op'); emit(0xc1)
    emit(0x78); at(SLEEP); emit(0x36, 0, 0xfb, 0x79, 0xb7); jp('sd_result')
    # SIGS[caller] = SIGS & D | C; A = new value. SVBK restored; clobbers E, HL.
    label('sigw_op'); ldhget(0x70); emit(0x5f); ld(6); ldhput(0x70)
    get(CURRENT_PID); emit(0x3d); at(SIGS); emit(0x7e, 0xa2, 0xb1, 0x77, 0x67, 0x7b); ldhput(0x70); emit(0x7c); ret()


def build_signals_service(g):
    """Bank-15 leaf: argument checks, identity, authority, pending bits."""
    globals().update(g)
    def at(b): T.at(emit, b)
    def at2(b): T.at2(emit, b)

    def ret_de(v):
        de(v); zero(); ret()

    label('service_signal_op'); get(GROUP_ACTIVE); emit(0xb7); jz('sg_einval')
    # SP+0 thunk, +2 sd_signal, +4 caller, +6 pid, +8 generation/mask, +10 sig.
    hl(6); emit(0x39, 0x5e, 0x23, 0x56, 0x23, 0x4e, 0x23, 0x46, 0x23, 0x2a, 0x66, 0x6f)
    emit(0x7c, 0xb7); jnz('sg_einval')                                # sig < 256
    emit(0x7a, 0xb3); jz('sg_self')                                   # pid 0: caller ops
    emit(0x7d, 0xb7); jz('sg_known')
    for s in (SIGINT, SIGKILL, SIGTERM):
        cp(s); jz('sg_known')
    jp('sg_einval')
    label('sg_known'); emit(0xf5, 0xc5)                                # push sig, generation
    call('pid_lookup'); jc('sg_esrch2')
    emit(0x5f, 0xc1, 0x7b); at2(GEN)                                   # E = descriptor
    emit(0x2a, 0xb9); jnz('sg_esrch1'); emit(0x7e, 0xb8); jnz('sg_esrch1')
    emit(0xf1, 0x57)                                                   # D = sig
    emit(0x7b); at(STATE); emit(0x7e, 0xb7); jz('sg_exited')
    emit(0x43); call('kill_check'); jc('sg_eperm')
    emit(0x7a, 0xb7); jz('sg_ok')                                      # probe
    cp(SIGKILL); ld(STATUS[SIGKILL]); jz('sg_act')
    emit(0x7a); cp(SIGINT); bc((STATUS[SIGINT] << 8) | P_INT); jz('sg_catchable')
    bc((STATUS[SIGTERM] << 8) | P_TERM)
    # B = default status, C = pending bit, E = descriptor. Bank 6 with IME
    # off so the scheduler's sig_chord never sees a half-updated byte.
    label('sg_catchable'); emit(0x7b); at(SIGS); emit(0xf3); bank6_enter(g)
    emit(0x79, 0xcb, 0x37, 0xa6); jz('sg_default')                     # not caught
    emit(0x79, 0xa6); jnz('sg_default')                                # already pending
    emit(0x79, 0xb6, 0x77)
    # ABI 6: wake the target if it sleeps in sig_wait (SIGS bit 7): READY
    # with SLEEP 0, the scheduler audit's invariant for every awake task.
    emit(0x87); jnc('sg_recorded')                                     # bit 7 -> carry
    emit(0x7b); at(STATE); emit(0x7e); cp(S_SLEEP); jnz('sg_recorded'); emit(0x36, S_READY)
    emit(0x7b); at(SLEEP); emit(0x36, 0)
    label('sg_recorded'); bank6_leave(g); emit(0xfb); jp('sg_ok')
    label('sg_default'); bank6_leave(g); emit(0xfb, 0x78)
    label('sg_act'); emit(0x43, 0x04); de(0); emit(0xb7); ret()        # A = status, B = d+1
    label('sg_ok'); ret_de(0)
    label('sg_esrch2'); emit(0xc1)
    label('sg_esrch1'); emit(0xf1); ret_de(ESRCH)
    label('sg_exited'); ret_de(EEXITED)
    label('sg_eperm'); ret_de(EPERM)
    label('sg_einval'); ret_de(EINVAL)
    # Caller operations: A = L = op, BC = mask.
    label('sg_self'); emit(0x55); get(CURRENT_PID); emit(0x3d); cp(NDESC); jnc('sg_einval')  # D = op
    at(SIGS); emit(0x7a); cp(OP_PENDING); jz('sg_take'); cp(OP_CATCH); jnz('sg_einval')
    emit(0x78, 0xb7); jnz('sg_einval'); emit(0x79); cp(P_INT | P_TERM); jz('sg_catch'); jnc('sg_einval')
    label('sg_catch'); emit(0xf3); bank6_enter(g)
    emit(0x7e, 0xcb, 0x37, 0xe6, P_INT | P_TERM, 0x5f)                  # E = previous mask
    emit(0x79, 0xcb, 0x37, 0x47, 0x7e, 0xe6, 0x0f, 0xb0, 0x77)
    jp('sg_self_done')
    label('sg_take'); emit(0xf3); bank6_enter(g)
    emit(0x7e, 0xe6, P_INT | P_TERM, 0x5f, 0x7e, 0xe6, 0xf0, 0x77)      # E = pending; clear
    label('sg_self_done'); bank6_leave(g); emit(0xfb, 0x16, 0); zero(); ret()

    # proc_info(pid, PROC_SIGNALS), B = descriptor: SIGS byte of a live
    # process (pending low nibble, caught high nibble), 0 once exited.
    label('info_signals'); emit(0x78); at(STATE); emit(0x7e, 0xb7); jz('info_a')
    bank6_enter(g); emit(0x78); at(SIGS); emit(0x46); bank6_leave(g); emit(0x78); jp('info_a')
