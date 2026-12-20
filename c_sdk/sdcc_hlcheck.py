"""Guard against an SDCC 4.6.2 SM83 code-generation defect (dead HL clobber).

SDCC 4.6.2 (#16705) can hold an address in HL across a conditional
expression and then use ``ldhl sp,#n`` to read a stack-resident operand of
that condition. That overwrites the address. Example: ``p[i] = f(i & 1 ? a : b)``
with ``int p[8], i`` on the stack. HL holds ``&p[i]``, the ternary reloads
HL with ``&i``, and the call's result is stored into ``i`` instead of
``p[i]``. The peephole pass then deletes the dead address computation, so
the final assembly is self-consistent and the defect can't be seen there.

In the unoptimised (``--no-peep``) assembly it is visible: HL is written and
then fully redefined before anything reads H, L or (HL). This module finds
that signature. The SDK compiles every unit a second time with ``--no-peep
-S`` and refuses to package an image whose code shows it.

The analysis is deliberately conservative: a label, branch, call or return
ends the straight-line region, so it reports only a definition that is
provably dead inside one basic block. It does not claim to find every SDCC
defect.
"""
import re

_FULL_DEF = re.compile(r'^(ld\s+hl\s*,|ldhl\s+sp|pop\s+hl\b)')
_BLOCK_END = re.compile(r'^(jp|jr|call|ret|reti|rst|halt|stop)\b')
# Instructions that compute a value into HL. Post-increment side effects
# ((hl+), inc hl) and pops that discard call arguments are not counted:
# SDCC leaves those dead routinely.
_WRITES_HL = re.compile(r'^(ld\s+[hl]\s*,|ld\s+hl\s*,|ldhl\b|(add|adc|sbc)\s+hl\b)')


def _uses(ins):
    """True if the instruction reads H, L, HL or memory through HL."""
    op, _, args = ins.partition(' ')
    args = args.replace(' ', '').replace('\t', '')
    if not args:
        return False
    if '(hl' in args:
        return True
    parts = args.split(',')
    if op in ('push',):
        return args == 'hl'
    if op in ('add', 'adc', 'sbc') and parts[0] == 'hl':
        return True
    if op in ('inc', 'dec', 'rl', 'rr', 'rlc', 'rrc', 'sla', 'sra', 'srl', 'swap'):
        return parts[-1] in ('h', 'l', 'hl')
    if op in ('bit', 'res', 'set'):
        return parts[-1] in ('h', 'l')
    if op == 'ld':
        return len(parts) == 2 and parts[1] in ('h', 'l', 'hl')
    if op == 'ldhl':
        return False
    # ALU ops with an implicit A destination: the operand is the source.
    return parts[-1] in ('h', 'l', 'hl')


def scan(text):
    """Return (function, line number, defining line, clobbering line) for
    every HL definition overwritten in the same basic block before use."""
    found = []
    func = None
    pending = None  # (line number, text) of an HL write not yet read
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split(';', 1)[0].strip()
        if not line:
            continue
        if line.endswith(':') or line.endswith('::') or re.match(r'^[\w$.]+::?$', line):
            if not line[0].isdigit():
                func = line.rstrip(':')
            pending = None
            continue
        if line.startswith('.'):
            pending = None
            continue
        ins = re.sub(r'\s+', ' ', line.lower())
        if _BLOCK_END.match(ins):
            pending = None
            continue
        used = _uses(ins)
        if _FULL_DEF.match(ins) and not used and pending is not None:
            found.append((func, n, pending[1], raw.strip()))
        if used:
            pending = None
        if _WRITES_HL.match(ins):
            pending = (n, raw.strip())
    return found
