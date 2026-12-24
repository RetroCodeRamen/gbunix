# TanuX: the name grows with the project

GB/UNIX began as a native, Unix-inspired operating system for the Game Boy Color. TanuX is the same project with a broader mission: native operating-system targets for very different machines, sharing application-facing semantics and portable source wherever practical. The Game Boy is the original target; a native BIOS x86 PC edition is under development. Neither the name nor this direction implies Unix certification, Linux compatibility or binary compatibility between processors.

The tanuki reference connects TanuX to Retro Code Ramen and its spirit of tinkering, transformation and getting more out of old hardware.

## Visual identity

**Name:** TanuX (capital T and X).

**Tagline:** One OS. Many Machines.

**Primary mark:** [TanuX wordmark](assets/tanux-logo.png). The large circular leaf sits beside a custom, forward-leaning wordmark with a distinctive cut in the X. Use the approved artwork rather than recreating it with an ordinary font.

| Color | Suggested reference |
| --- | --- |
| Mountain navy | `#0B3F56` |
| Copper | `#AD673B` |

These are working palette references, not measured color specifications. On 2026-12-23 the owner changed the logo's ring and wordmark from forest green (`#23463A`) to the desktop's mountain navy (`#0B3F56`, the `navy` token in the [GUI guide](contract/GUI-GUIDE.md)); the copper leaf is unchanged. The supplied PNG is the current artwork master. A vector master remains future work. The first Game Boy pixel-art adaptation is the generated 160 × 144 boot splash in `kernel/splash_art.py` (cream F4ECD4, copper AD673B, forest 23463A, deep green 12261F; moving to mountain navy 0B3F56 and deep navy with the logo change).

## Public identity now, runtime branding at the next qualified release

- [x] Introduce the brand, approved artwork and history in the root README and documentation index.
- [x] Separate the public project identity from runtime and release qualification.
- [x] Integrate the branding commit with the qualified 0.7.4 Game Boy and PC P2a baseline.
- [ ] Review user-visible boot, version and About screens; adapt the artwork to each target's display and ROM budget. Game Boy boot splash: shipped in 0.7.4 with emulator qualification on both SRAM profiles; physical validation remains pending; see [TanuX splash](TANUX-SPLASH.md). Version and About screens remain.
- [x] Run target-specific tests and record [0.7.4 release qualification](QUALIFICATION-0.7.4.md).
- [ ] Update release notes, public-facing download labels and the Retro Code Ramen project page, distinguishing shipped features from plans.

Existing GB/UNIX releases, tags, package identifiers, ABI names and tool paths are historical or technical identifiers. Keep them intact until a deliberate, separately tested migration is appropriate. The public repository is transitioning from `RetroCodeRamen/gbunix` to `RetroCodeRamen/tanux`; historical release assets are not renamed. The next release notes should make the lineage explicit so users can still find old downloads.

Do not claim an x86 release or cross-target application compatibility before those are demonstrated. One OS. Many Machines. is the project's direction, not a claim that every program already runs everywhere.
