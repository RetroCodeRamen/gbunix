# TanuX: the name grows with the project

GB/UNIX began as a native, Unix-inspired operating system for the Game Boy Color. TanuX is the same project with a broader mission: native operating-system targets for very different machines, sharing application-facing semantics and portable source wherever practical. The Game Boy is the original target; a native BIOS x86 PC edition is under development. Neither the name nor this direction implies Unix certification, Linux compatibility or binary compatibility between processors.

The tanuki reference connects TanuX to Retro Code Ramen and its spirit of tinkering, transformation and getting more out of old hardware.

## Visual identity

**Name:** TanuX (capital T and X).

**Tagline:** One OS. Many Machines.

**Primary mark:** [TanuX wordmark](assets/tanux-logo.png). The large circular leaf sits beside a custom, forward-leaning wordmark with a distinctive cut in the X. Use the approved artwork rather than recreating it with an ordinary font.

| Color | Suggested reference |
| --- | --- |
| Navy (ring and wordmark; GUI guide mountain navy) | `#0B3F56` |
| Copper | `#AD673B` |

These are working palette references, not measured color specifications. The supplied PNG is the current artwork master. A vector master remains future work. Until 2026-12-23 the ring and wordmark were forest green `#23463A`; the owner moved them to navy, keeping copper and cream. The first Game Boy pixel-art adaptation is the generated 160 × 144 boot splash in `kernel/splash_art.py`, now in navy: cream F4ECD4, copper AD673B, navy 0B3F56 (ring and wordmark), deep navy 06222F (prompt); CGB BGR555 6BBE, 1D95, 28E1, 1480.

## Public identity now, runtime branding at the next qualified release

- [x] Introduce the brand, approved artwork and history in the root README and documentation index.
- [x] Separate the public project identity from runtime and release qualification.
- [ ] Integrate the branding commit with the next qualified Game Boy development baseline and coordinate the PC branch.
- [ ] Review user-visible boot, version and About screens; adapt the artwork to each target's display and ROM budget. Game Boy boot splash: merged into the `v11-gbc-desktop-integration` development branch with focused emulator tests passing on both SRAM profiles; full qualification and physical validation are pending; see [TanuX splash](TANUX-SPLASH.md). Version and About screens remain.
- [ ] Run target-specific tests after runtime branding changes and include them in the next release qualification.
- [ ] Update release notes, public-facing download labels and the Retro Code Ramen project page, distinguishing shipped features from plans.

Existing GB/UNIX releases, tags, package identifiers, ABI names and tool paths are historical or technical identifiers. Keep them intact until a deliberate, separately tested migration is appropriate. The public repository is transitioning from `RetroCodeRamen/gbunix` to `RetroCodeRamen/tanux`; historical release assets are not renamed. The next release notes should make the lineage explicit so users can still find old downloads.

Do not claim an x86 release or cross-target application compatibility before those are demonstrated. One OS. Many Machines. is the project's direction, not a claim that every program already runs everywhere.
