# TanuX PC platform differences

The Game Boy edition is the reference. This file records each PC
divergence and the reason. Provisional entries are marked. QEMU is not
ThinkPad validation.

## Graphical contract

The owner GUI guide, [GUI-GUIDE.md](../../docs/contract/GUI-GUIDE.md),
and the owner mockups in [docs/contract/gui/](../../docs/contract/gui/)
are the graphical contract on every platform (owner C-043). The PC's
640×480 4:3 display is a Compact-mode display. Until the PC has
Compact mode, it may show the Game Boy mode scaled (the 3× canvas,
C-021) as a stopgap. That canvas exists for programs that draw graphics
(see Graphics canvas below); 20×18 text programs still use VGA text (see
Display). Known conflicts
with the guide are listed in
[NOTES-X86-TO-GBC.md](../../docs/contract/NOTES-X86-TO-GBC.md)
(2026-12-23, PC adopts owner C-043); 2026-12-24 fixed the colour and
shared-logo items (below).

### Palette tokens on the PC (2026-12-24)

- **One PC token table:** `x86/kernel/palette.h`. `TX_RGB_*` holds the
  guide's reference values unchanged (cream `F3EEDB`, ink `1D3A32`,
  copper `A55B2A`, navy `0B3F56`, border-light `8C8A78`, border-dark
  `333E37`, accent-paint `F27D16`, accent-notes `0B3F56`, accent-tasks
  `9A3423`). No PC value is tuned yet. QEMU shows them exactly. The
  ThinkPad 380ED panel is unvalidated and may need tuning later.
- **VGA text:** `vga.c` sets the attribute palette to identity, turns
  blink off, and loads DAC entries 0–15 from the table. `TX_VGA_*`
  gives each token a text colour index. Cream is 0 and ink is 7, so
  attribute `0x07` (still written by the real-mode power-off stub)
  renders ink on cream. The console is ink on cream. The first boot
  line is navy on cream. The scrollback `SCROLL` marker is an inverted
  ink pill (guide focus cue).
- **Row palettes (`gb_rowcolor` 0–7):** these follow the Game Boy
  reference `kernel/color.py`: the text colour (palette colour 3) on a
  row background (colour 0). 0 is ink on cream and 1 cream on navy,
  both tokens. 2 teal, 3 green, 4 amber, 5 red, 6 gray and 7 sky
  backgrounds use the Game Boy colours, widened from BGR555. They are
  not guide tokens: the Game Boy has not named tokens for them. The
  text colours are tokens: cream for white text, ink for dark text,
  border-dark on gray. **Divergence:** Game Boy white text (`7FFF`)
  renders as cream, and Game Boy near-black text renders as ink.
  Reason: guide rule 3. Before this step the PC drew coloured text on
  black (`0x07, 0x0F, 0x0A, …`), which matched neither edition.
- **Splash:** `x86/tools/mksplash.py` renders the one shared logo,
  `docs/assets/tanux-logo.png`, and builds its 16-entry palette from
  the cream, copper and navy tokens plus blends. The shared logo draws
  ring and wordmark in navy on a light field, and since owner answer
  OQ-12 (2026-12-24) the PC splash renders those strokes and the
  `PRESS ANY KEY` prompt in the **navy** token too (earlier PC builds
  used ink, from the guide's old "forest ring"). The leaf is copper.
  This is a per-platform rendition (guide rule 5), not a second
  source. No divergence from the Game Boy: its `kernel/splash_art.py`
  moves its forest ring and deep-green prompt to navy shades in its own
  step. `x86/assets/tanux-logo.png` is an owner-placed copy of the same
  navy logo (2026-12-24); the build and `palette-test` use only
  `docs/assets/tanux-logo.png`.

### Graphics canvas (2026-12-25)

`gb_gfx_show(1)` switches to VGA mode 12h (640×480, 16 colours) and draws
the 160×144 canvas at the `/etc/screen.conf` scale, centred on cream: 3×
= 480×432 at (80, 24), 2× = 320×288 at (160, 96). Tiles, font, flips and
palettes follow `docs/GRAPHICS.md`. Differences from the Game Boy:

- **Colours.** The Game Boy has 8 palettes of 4 colours; mode 12h shows 16
  colours at once. The five palettes with a token (0, 1, 2, 4, 5) need
  exactly 16 and are shown as they are, except that tokens replace cream,
  navy, the two borders, white (cream) and near-black (ink), as in the row
  palettes above. Palettes 3, 6 and 7 have no token (C-050) and use
  near colours: 3 (green) shows as a teal ramp, 6 as grays, 7 as blue-green.
  This is why no VESA 256-colour mode is needed.
- **Two text screens.** `gb_clear`, `gb_cell` and `gb_refresh` still draw
  on VGA text, not in graphics. `gb_refresh` hides the canvas, as on the
  Game Boy. Desk works this way: `gbtop` opens on the text screen and the
  canvas returns with Desk. Provisional.
- **Console text.** Text printed while the canvas shows is kept and is on
  the text screen afterwards.
- **One owner.** While a program shows the canvas, graphics calls from
  another one return -1. The Game Boy refuses every graphics call from a
  program that is not in the foreground; the PC does not track that yet,
  so a background program can load tiles, or show its canvas, while none
  is shown.
- **Child programs.** The text screen returns when the program calls
  `waitpid`, not already when the child starts.
- **`gb_pointer`** is missing. No shared program uses it.

### Mouse and pointer (2026-12-25)

`mouse.h` is the shared file, so the arrow keys move the pointer as the
D-pad does. Differences from the Game Boy:

- **A mouse.** It is a second source of the same events (C-033), as
  `docs/INPUT.md` planned for a dock mouse. Left, right and middle are
  primary, secondary and menu: A, B and Start. Provisional, because the
  Game Boy has no mouse to compare with. A two-button mouse or the
  TrackPoint has no menu button; Ctrl does that.
- **Speed.** One mouse count is one screen pixel, without acceleration.
  Provisional, until it is tried on the ThinkPad.
- **Frame rate.** 50 input events a second, from the 100 Hz timer; the
  Game Boy has 60. The arrow-key pointer is a sixth slower.
- **Short presses.** The PC reports a key or click that was over before the
  next frame. The Game Boy samples and misses it. The PC has interrupts for
  both devices.
- **Pointer colours.** Ink, cream and amber from the PC palette stand for
  the Game Boy's dark outline, white and amber.
- **TEXT mode** of `gb_input_read` and `gb_keyboard_show` are not built.

### GBUI windows (2026-12-25)

The PC builds the shared GBUI sources unchanged, so windows, menus, dialogs
and the text area look and act as on the Game Boy, and every click target is
a canvas cell, whatever the scale. Differences:

- **Prompts.** `gbui_prompt` uses the text screen on both editions. On the
  PC that is the 80×25 console: the title is the prompt (`Your name (11
  max)> `) and the keyboard types the line. Enter accepts and Ctrl+D
  cancels; Esc does nothing there, as at every PC prompt.
- **After a prompt.** Earlier text and the scrollback are gone when the
  program ends, because the shared source clears the text screen first. The
  prompt line stays above the new shell prompt.
- **Dialogs with the keyboard.** Enter clicks what the pointer is on; it is
  not an OK key. This is the Game Boy behaviour, kept on purpose. Esc
  cancels.
- **`filecopy`** has these dialogs now. Earlier PC builds had a text
  version in which Enter confirmed.
- **File picker.** `ui_pick`, `gbui_browse` and `gbui_status` are the shared
  source too. Files uses them; there is no difference.

### Desk (2026-12-25)

The PC builds `c_sdk/sdcc/desk.c` and `desk_art.h` unchanged (C-034), so the
picture, menus and click targets are those of the Game Boy. Differences:

- **Files** (`files.c`, `fileview.c`, `fileops.c`, unchanged) looks and works
  as on the Game Boy, with two temporary differences:
  - **No Run button for PC programs.** `fileview.c` looks for the Game Boy GBX
    versions 4 to 6. PC programs have version 1 and `0x86` after it (C-003), so
    the preview shows them as dots, with the button off. It offers Run for the
    test file `sm83gbx`, which cannot start here (`Unable to open`). The fix
    belongs in the shared source and is requested in the notes.
  - **Places > Processes** shows `Unavailable`: the PC has no `/proc` yet.
- **Paint** (`paint.c`, unchanged) has no difference of its own. A saved
  picture is in RAM until a clean shutdown, like every file here.
- **Notes** (`notes.c`, `notesmenu.c`, unchanged) takes typed characters
  (C-042c). Enter alone therefore always starts a new line. Alt+Enter is A
  without the character: it goes to the character picker and puts the chosen
  letter in the text, as A does on the Game Boy. Alt alone changes the
  picker's page. Esc is B, so it deletes a character as Backspace does, or
  leaves the picker. Save as uses the text-screen prompt described above.
- **Between Notes and its menu** the PC switches to the text screen and back,
  because `spawn_fg` gives the child the text screen. The Game Boy does the
  same, but a PC monitor may take a moment to follow.
- **After Desk.** Exit to shell returns to the 80×25 text screen with the
  earlier text still there, unless a program started from Desk cleared it.
- **Mouse and keys** are as in "Mouse and pointer" above. Desk never needs a
  mouse.

### Plan: Compact mode (provisional)

Not built; recorded so the next display steps have one target (C-039,
C-043, guide §2). The owner has not scheduled Compact tiling (guide
rule 6).

1. **Done:** the scaled Game Boy stopgap, above.
2. **Compact mode later (owner request).** Same 640×480 mode 12h
   surface. Desk draws the top panel (leaf, Apps, Places, System;
   Safe, clock), the bottom panel (Desk, active app pill, `N/4`) and
   the icon column, and gives the active app a tile beside the icon
   column. The app gets its content area from Desk (guide rule 1)
   through `gfx_area` (C-051), which the PC already has; today it
   returns the full 160×144 canvas.
3. **Choice in `/etc` (C-039):** provisional `/etc/screen.conf` key
   `mode=gameboy` (the stopgap) or `mode=compact`, beside today's
   `scale=`. The Game Boy has not decided this; the file grammar is
   only extended once the Game Boy names the key.
4. **Risks:** mode 12h is planar, so each pixel write costs plane
   selects. A 480×432 frame is 26 KiB per plane. The 32 MiB goal is
   unaffected. Text-mode scrollback (400 lines) stays in text mode.

## Recorded divergences

| Topic | Game Boy | PC | Reason |
|---|---|---|---|
| Starting directory | `/home` | `/home` for G-Shell (C-009c, 2026-12-24). Kernel fallback shell and its `run` children start at `/` | No divergence for G-Shell. The kernel shell has no Game Boy counterpart (OQ-8, settled); it keeps `/` so its flat packed view and `run NAME` stay unchanged |
| Root listing | `/` lists folders and root files; programs only in `/usr/bin` | Same (C-006b, 2026-12-24). Earlier PC builds also listed every packed program at `/` | No divergence. The old PC listing was a retained-test aid and made `/` look like `/usr/bin` (owner bug report, 0.7.4.1) |
| Explicit `/NAME` launch | `/echo` is not a file: `Command not found` | Same (C-006b, 2026-12-24). Earlier PC builds ran `/usr/bin/NAME` | No divergence. The old alias in `ns_spawn` served retained tests, which now type `/usr/bin/NAME` or the bare name |
| Pager wrap fixture | No pager | Test-only `/usr/bin/pgwrap.txt` packed from `x86/tests/fixtures/pgwrap.txt` | Keeps pager test text out of the user manual (owner, 2026-12-24). Packed beside the reject fixtures because TRD1 has no test-only area; `pg /usr/bin/pgwrap.txt` is harmless to users |
| Prompt | Title bar `G-Shell  ` and the current directory, 20 cells | The current directory inline, `/home> `, from a title of up to 37 cells | Owner PC prompt, 2026-12-22; the directory follows C-052 (2026-12-24). Same shared `gsh.c`; the wider console shows more of the path |
| Submitted command | Typed in the prompt area; G-Shell prints `> LINE` in the output | The PC readline erases the typed `> LINE`, so G-Shell's print completes `/home> LINE` on the same row. The serial log keeps both lines. If a job printed into the row, the screen shows both too | The PC prompt is inline in the output (C-011b), and serial cannot erase. Same shared `gsh.c` |
| `ls` width | Columns at 20 cells | Columns at 80 | Same shared `ls.c` (C-053); `gb_console_size` differs (C-041) |
| Packed name length | 11 | TRD1 packed names may be 15; overlay create and rename stay at 11 | TRD1 dirent slots are 15 bytes. Overlay names follow GBC 11 so `dir_next` can copy the name, or the name plus `/`, into the 13-byte GBC entry buffer |
| Writable store | GBUFS on battery SRAM | RAM overlay, saved to the boot floppy at a clean shutdown | A floppy is too slow to write at every change (C-036, owner default `fast`) |
| Overlay capacity | 112 records, ~118 KiB blocks | 128 entries, 1 MiB | Owner P4b bound for this slice |
| `/rom` view | Present | Absent | No cartridge ROM; packed TRD1 is the factory image |
| Console colours | Row palette 0 dark text on cream LCD | Palette tokens: ink on cream; row palettes 0–7 as Game Boy text-on-background with cream / ink text (see Palette tokens on the PC) | Guide rule 3 (C-043); the VGA DAC is programmed from `x86/kernel/palette.h` |
| Display | 20×18 LCD | Native VGA text 80×25; 20×18 text programs use part of that screen; graphics programs get the 160×144 canvas at 2× or 3× on 640×480 | See Graphics canvas above. `x86/kernel/display.h` holds the sizes and `/etc/screen.conf` the scale; the graphics resolution belongs to the driver ([DRIVERS.md](DRIVERS.md)) |
| Keyboard | Handheld buttons; A appends, B deletes, Start submits | Keyboard first: Enter = A, Esc = B, lone Ctrl = Start, lone Alt = Select, Space and Tab ordinary | Owner decision 2026-12-23 revising C-012 and OQ-2. Game Boy buttons emulate a keyboard on a handheld; the PC uses a real keyboard. Enter still submits a text line because that is PC confirm. At a PC text prompt Esc (B) does not submit and does not delete; Backspace deletes. Game Boy readline B deletes the last character |
| Reboot / shutdown | `restart` or `reboot yes`; no software power-off | `reboot` and `shutdown` with no confirmation word; ABI v0 `sys_reboot` (50) and `sys_poweroff` (51); APM, then QEMU PM1a / isa-debug-exit only when the test-only QEMU methods flag is set, then the safe-to-turn-off halt | PC hardware can reset and power off; GBC confirmation words stay GBC-only. Calls 50 and 51 are PC-only (C-023, C-024b). QEMU ports are not written on the ThinkPad |
| Kernel-shell return | Recovery `gsh` | Kernel-shell `gsh` relaunches `/usr/bin/gsh` | Owner hardware note 2026-12-22: after G-Shell exit the fallback shell needs a named return command |
| Fault status | Session abandon | 255 | PC ring-3 recovery |
| Forced `proc_kill_gen` | 143 | 143 | Matches GBC M4a |
| SIGKILL default | 137 | 137 | Matches C-015b |
| Manual reader | On-device manual | `pg /MANUAL.TXT` (`pg MANUAL.TXT` only after `cd /`) | PC-only pager; `more` and `less` stay reserved |
| Motd pager hint | Game Boy greeting is edition-specific | `/motd.txt` includes `Type pg /MANUAL.TXT for the manual.` and `hwtest tests this PC.` | PC ships an 80-column packed manual; the Game Boy LCD is 20 columns. The hint uses the absolute path because G-Shell starts in `/home` |
| Pager | No catalog pager | PC-only `/usr/bin/pg` from `x86/user/pg.c` | C-007b / C-032j: catalog-free name; VGA 80×25; GBC has no pager yet |
| Jobs probe | GBC `topworker` / G-Shell `kill` | PC-only `/usr/bin/jobloop` from `x86/user/jobloop.c`, beside the shared `topworker` | `topworker` prints nothing. `jobloop` remains the looping diagnostic that prints `jobloop: live`, then `jobloop: tick`. The one-argument SIGKILL helper is used by the jobs test |
| Copied `gsh.c` parentheses | SDCC accepts `while(c=*s++)` in `parse_pid` | Shared app objects add `-Wno-error=parentheses`; the warning stays visible | Shared sources must stay unchanged. PC GCC treats that assignment as `-Wparentheses` under `-Werror`. Kernel, `x86/sdk`, and PC-only helpers still fail on it |
| Process generation | 15-bit GBC generation | 32-bit generation stamp | PC identity already uses a 32-bit stamp. Shared `proc_info` returns `int`, so a stamp past 2³¹ is negative; `-1` still means unavailable |
| Session-root kill | GBC PID 1 is the session root | Any direct child of kernel PID 1 may signal any other user process | PC PID 1 is the kernel session. G-Shell is one such child; kernel-shell `run` starts another |
| G-Shell `kill 1` | `Not permitted` (PID 1 is the session shell) | `No such job` | PC PID 1 is the kernel session and is not a held user identity, so `proc_signal` returns `SIG_NOPROC` |
| Pager keys | — | Space page, Enter line, `b` back, `q` quit | PC text keys; GBC stdin is line-oriented, so a later shared pager needs a raw key path |
| Pager width | 20-column LCD | Hard-coded native 80 columns until a console-width call exists | C-021; neither edition has that call yet. 80 is the PC VGA width, not 160×144 |
| Pager screen | — | `gb_console_reset` clears VGA text and scrollback on each page | Need a blank 80×25 page; `gb_clear` would enter the 20×18 tile map |
| Persistence | Immediate SRAM | Fast mode: `shutdown`, `reboot` and Ctrl+Alt+Del write the files to the boot floppy, and the next start loads them. A power cut loses the changes since then, and the next start warns. `mode=live` is accepted but works as `fast` and says so; live mode and `sync` come in 0.8. Missing `store.conf` means `fast` | A floppy is slow and has no battery RAM (C-036) |
| Failed save | Cannot happen at power-off: SRAM is already written | The kernel prints `store: not saved:` and the reason, the machine keeps running, and `shutdown` or `reboot` prints `Shutdown denied` or `Reboot denied` with status 1 (C-055). Ctrl+Alt+Del stops too | A floppy can be full, write-protected, missing, exchanged or bad. Going on would lose the files; switching the power off still gives them up on purpose. The kernel messages are provisional |
| Room for files | GBUFS size of the cartridge; a write fails when it is full | RAM holds 1 MiB, one saved copy 485 KiB; more shows as `the floppy is full` at shutdown | Two copies share the free floppy space, so that a failed save never damages the good one |
| Terminal in a pipeline | Only the foreground stage owns the terminal | The pipe itself works as on the Game Boy (`docs/STREAMS.md`), but the first stage can still read keys with the key calls and draw on the screen, as in `pg FILE \| cat` | The PC has no terminal owner yet |
| Errors with `>` | Descriptors 1 and 2 share one route | A pipe takes both, as on the Game Boy; a file redirect takes only descriptor 1, so error messages stay on the screen | Older PC behaviour, not changed by the pipes step |
| Timer rate | 64 Hz VBlank | 100 Hz PIT; quantum still 2 ticks | PC timer hardware |
| Process slots | 9 process slots | 5 held identities | Provisional. Enough for the deepest use today: G-Shell, Desk, Files, Notes and its menu. Each slot costs a 4 KiB kernel stack; `USER_PROC_SLOTS` can grow toward 16 |
| Packed ramdisk names | Factory GBX catalog | TRD1 cap 80 names and 320 KiB | Game Boy factory count is a different store. The 48-name and 256 KiB caps could not hold the remaining portable factory command-line programs plus PC-only probes. This CLI slice packs `fmtdemo`, `readline`, `sdstream` and `streamdemo`. Packed `args` still ships `c_sdk/sdcc/args.c` until a later C-007b rename. Packed `formattest` still ships `c_sdk/sdcc/formattest.c` beside factory `sdfmt`. Remaining portable names are in [PARITY-NOTES.md](PARITY-NOTES.md) |
| FILE slot count | SDCC `stream.c` keeps four FILE slots for fds 3–6 | PC shim keeps five FILE slots for fds 3–7 | PC `open` already allocates fds 3–7. FILE layout is not an ABI |
| User `--gc-sections` | SDCC links the needed library objects | PC user links drop unused SDK functions | The 320 KiB ramdisk window ends at VGA scrollback `0x00090000`. FILE stdio must not grow every packed image |
| Overlay write chunk | GBC raw write up to 255 bytes | Kernel commits overlay writes in 64-byte chunks | Bounded kernel copy buffer; committed prefix still advances the fd |
| Kernel-shell `run` | Recovery launches factory paths | Kernel-shell `run` still loads packed ramdisk names | Retained P3c/P3d transcripts use the flat packed view; G-Shell `spawn` is overlay-aware |
| Factory directory IDs | Six GBUFS directory IDs with SRAM bindings | Six synthesized PC dirs (`/usr`, `/usr/bin`, `/usr/local`, `/usr/local/bin`, `/etc`, `/boot`) plus protected `/` and `/home` | PC packed image has no `/bin` or `/lib`; stable IDs are 1–7 |
| `/boot` | Ordinary factory directory with `version` and `kernel.info`; a saved file can hide a factory one | Read-only (`-EROFS`) and holds only `version`, generated from `VERSION` and `x86/MILESTONE` | C-006b, C-027g. The file must match what kernel `version` prints, so it cannot be edited. `kernel.info` describes the Game Boy ROM |
| `/etc` protection | GBC `/etc` is an ordinary factory directory | PC `/etc` stays, like `/home` | Packed factory configs would not follow a rename without factory-directory bindings. Provisional until those bindings exist |
| Factory `/etc` files | Blank GBC storage gets no config file; a missing file means built-in defaults | The boot floppy packs `/etc/input.conf` (`set=keyboard`), `/etc/screen.conf` (`scale=3`) and `/etc/store.conf` (`mode=fast`) | The PC factory image is the floppy, not a blank save. Missing `input.conf` still means the keyboard set. Missing `screen.conf` still means scale 3. Missing `store.conf` still means `fast`. `/etc/input.conf` is provisional until the Game Boy edition agrees the name |
| PC input set | Joypad buttons; later a keyboard dock | Keyboard is the platform input set. Keys still map onto Game Boy buttons (C-012) | C-039: each platform has its own input set. Shared apps still call `gb_key`. Rollback of the key-to-button map waits until those apps can handle a missing Game Boy button |
| Display query | No packed `screen` program | PC-only `/usr/bin/screen` and ABI v0 `display_info` (53) | The Game Boy LCD has no scale setting. `screen` is absent from `docs/PROGRAM-CATALOG.md` (C-007b). Provisional until the Game Boy edition names a shared display query |
| Input query | No packed `input` program | PC-only `/usr/bin/input` and ABI v0 `input_info` (54) | The Game Boy has no `/etc/input.conf` yet. `input` is absent from `docs/PROGRAM-CATALOG.md` (C-007b). Provisional until the Game Boy edition names a shared input query |
| Store query | No packed `store` program; GBC SRAM has no fast/live switch | PC-only `/usr/bin/store` and ABI v0 `store_info` (55) | Fast floppy mode is a PC divergence (C-036c). `store` is absent from `docs/PROGRAM-CATALOG.md` (C-007b). Provisional until the Game Boy edition names a shared store query |
| Copied `c_sdk` app warnings | SDCC accepts mixed `int`/`unsigned` compares such as `filecopy.c` `n>65520u-total` and `head.c` `i<got`, unused `main` parameters in `true.c` / `false.c`, and the one-line `if` plus following statements in `strings.c:19` | `filecopy.o` and every `CSDK_CLI` object add `-Wno-error=sign-compare`; `CSDK_CLI` objects also add `-Wno-error=unused-parameter` and `-Wno-error=misleading-indentation`. The warnings stay visible. Copied apps keep `-Wno-error=parentheses` | Shared sources must stay unchanged; PC GCC treats those compares as `-Wsign-compare`, unused `argc`/`argv` as `-Wunused-parameter`, and `strings.c` `if(n==4) putchar(10); close(fd);` as `-Wmisleading-indentation`. Kernel, `x86/sdk`, and PC-only helpers still fail on them |
| Console size values | `gb_console_size` reports the Game Boy console (20 columns) | `gb_console_size` reports the live VGA text console: 80 columns, 25 rows, 400 kept lines (ABI v0 `console_size`, 56) | Same prototype and field numbers (C-041). The values differ because PC console text is VGA 80×25 with a 400-line scrollback (C-032k), not the 20×18 LCD. The 20×18 canvas-mode grid is never reported |
| Console probe | No `conprobe` program | PC-only `/usr/bin/conprobe` prints `gb_console_size` and the `gb_key_char` codes | QEMU check for the shared calls (C-041, C-042). `conprobe` is absent from `docs/PROGRAM-CATALOG.md` (C-007b) |
| Self-test `hwtest` | `c_sdk/sdcc/hwtest.c`: ROM and SRAM banks, WRAM, GBUFS, LCD palettes, joypad | Same name and summary style, own source `x86/user/hwtest.c`: files, processes, signals, timer, text programs, `/etc`, keyboard, scrollback. Skips with `s` (Game Boy START) and also writes `/home/hwtest.log` | The Game Boy checks need cartridge hardware. A keyboard test cannot use a tested key as its skip key (C-100) |
| Self-test start condition | Refuses while persistent jobs run: `Run bgstop first.` | Refuses while any other job is held: `Stop other jobs first` | The PC has five process slots and no `bgstop`; the checks need every free slot |
| Open files during namespace change | A8 namespace calls require closed descriptors | Unlink, rename, or restore of an open file keeps that descriptor on the retired slot until the last close | PC descriptors hold a slot index; orphaning the slot prevents a reused entry from aliasing another file |
| `malloc` heap | `kalloc` grows the program inside its 4 KiB bank, so the heap is what code and data leave free. `PROC_BYTES` grows with it | Fixed 4,080-byte heap in the program's BSS, present only in programs that call `malloc`. PC `proc_info` reports 0 for `PROC_BYTES`, with or without a heap | PC images are not confined to a 4 KiB bank. 4,080 bytes is the most one Game Boy call can add, so every request that fits there fits here, and 4,096 or more fails on both. Steps, zeroing, `NULL` cases and no `free` are the same |
| Plain `char` | Unsigned (host-C and SDCC) | Signed in i386 GCC. `cblock.o` is compiled with `-funsigned-char` | `cblock.c` compares a `char` with `i&255`, which fails from 128 up when `char` is signed. Other shared objects keep the GCC default |

## Provisional

- Overlay IDs start at 112, after packed IDs `32+index` through the
  80-name ramdisk cap. `dir_next` keeps packed IDs `32+index`
  after copy-up so the GBC last-ID-plus-one walk stays valid.
  `resolve` of a copied-up packed file returns the overlay ID.
  Overlay IDs stay below 255. The 13-byte `dir_next` entry holds
  the name; the ID is the returned int.
- `gb_replace_if` is atomic in RAM: a failed replace keeps the old bytes.
- Ctrl+C is recorded as SIGINT. Readline still discards it, so the
  G-Shell prompt stays alive. Delivery to a non-root foreground job
  is a later slice.
- Packed `procdemo`, `proc_root`, and `proc_peer` compile from unchanged
  `c_sdk/sdcc` sources. PC `send` / `recv` / `recv_wait` currently
  return `-1`, so the IPC handshake does not complete. `proc_root` and
  `proc_peer` also require PIDs 1 and 2; PC PID 1 is the kernel session.
- Direct children of a PID-1 child may signal sibling jobs. The Game
  Boy also requires terminal ownership for that sibling rule. The PC
  does not track terminal ownership yet.
- A failed detach or cleanup during `proc_signal` termination returns
  `SIG_DENIED`. GBC has no matching internal-failure result.
- PC G-Shell history uses Up/Down at the prompt (owner C-012). GBC
  uses Select+Up/Down. Alt held with Up/Down gives the GBC Select
  chord. Tab is an ordinary key after the 2026-12-23 mapping.
- VGA scrollback keeps 400 lines of 80 columns. GBC G-Shell keeps a
  32-row, 20-column circular buffer. The PC buffer is larger because
  the VGA console is 80×25 and ThinkPad output ran off the screen.
  Those 64,000 bytes sit at conventional `0x00090000` so kernel BSS
  and stack stay below the ramdisk at `0x00040000`. That window
  assumes conventional RAM through `0x0009F9FF`.
- Shift+PageUp/PageDown and Shift+Up/Down are PC-only scroll keys
  (C-012). They never appear as Game Boy buttons.
- While scrolled back, the PC paints `SCROLL` on columns 74–79 of
  the last VGA row. Those six cells hide look-back text. GBC shows
  its own control line.
- At a PC text prompt, Backspace deletes on release or on the first
  auto-repeat. GBC B deletes immediately. The delay lets Backspace
  held with Up/Down act as B+Up/Down without first erasing a
  character. If another key arrives while Backspace is still held,
  the delayed delete is queued first. A release after auto-repeat
  does not delete an extra character. Full-screen programs see B on the
  Backspace press, and its typed byte comes with that press, so one
  Backspace is one `gb_key()` result (C-042b). Esc at that same prompt is B: it does not submit
  and it does not delete. Owner C-012 makes Backspace the text-entry
  delete key, so PC readline does not copy Game Boy B-as-delete.
- Holding Esc or Backspace (B) and then tapping Ctrl gives B+Start.
  In the unchanged editor that prints `Cancelled.`, matching the
  Game Boy chord. Lone Ctrl is Start only when no other key is held.
- The PC hides the VGA hardware cursor while looking back and while
  a GBC-cell app owns the screen. The live text console restores the
  BIOS cursor-start scanline. GBC has no separate hardware cursor.
- `gb_console_size` returns the kept lines (400) for an unknown field,
  as the Game Boy macro does (32 there). No longer provisional,
  2026-12-24; earlier PC builds returned 0.
- `gb_key_char` and `gb_key` on the PC follow C-042b (no longer
  provisional, 2026-12-24): printable ASCII, Enter 13 and Backspace 8
  only, Tab types nothing, and each typed key ends one `gb_key()` wait.
  Ctrl or Alt held with a printable key or Tab that has no chord of its
  own (Ctrl+S) types nothing (2026-12-25). Ctrl or Alt held with Enter is
  the A button and types nothing (C-042c). A keyboard needs this because its
  plain Enter gives both; the Game Boy's A button never types a character.
- Shift scroll keys pressed while a program is printing are dropped.
  New output already returns to the live bottom, so a queued delta
  would otherwise apply late at the next prompt.

## Shared limits

Audit for owner clause C-044, 2026-12-25, by reading the sources. The PC
SDK headers now define the C-056 names at today's values
([SDK-X86.md](SDK-X86.md)). No limit has been raised yet: the parity sweep
(P4g) does that. "Proposed" is the PC value for that step, not built or
tested. Paths without a folder are in `c_sdk/sdcc/`; `ports/grep.c` and
`ports/uniq.c` are in `c_sdk/`. Line numbers are of this date.

### Paths, lines and arguments

| Limit now | Where | What the user notices | Proposed |
|---|---|---|---|
| Command line, 37 | `gsh.c:9`; kernel `gshsvc.h:11` | The 38th key is ignored | `GB_LINE_MAX` 127 |
| Script line, 37 | `sh.c:11`, `:144` | `sh: bad line`, and the script stops | `GB_LINE_MAX` 127 |
| Prompts, 37 | `gbtop.c:16`; `lib/gbui_prompt.c:7`, `:10` | The 38th key is ignored | `GB_LINE_MAX` 127. The kernel writes up to that many bytes, so both sources must use the name first |
| Path, 37 | `gsh.c:9`, `sh.c:11`, `filecopy.c:8`, `:16`, `:53`, `:56`; kernel `syscall.h:97`, `ns.h:11`, `overlay.h:16`, `user_ctx.h:132` | A deeper folder or longer path fails, for example `cd failed`. A copy target loses 7 more characters to `.gbcopy` | `GB_PATH_MAX` 127 |
| Path in Files and Notes, 37 | `files.c:8`, `fileops.c:9`, `:55`, `:65`, `notes.c:19`, `:52`, `lib/file_picker.c:7` | `Path too long` in Files, `Not saved` in Notes | `GB_PATH_MAX` 127 |
| Prompt title, 37 | `gsh.c:205`; kernel `gshsvc.h:14` | A directory over 28 characters shows as `...` and its end | `GB_PATH_MAX`, but the prompt must leave room to type |
| Path in GBTop, 37 | `gbtop.c:56`, `:137` | A longer path is cut | Needs a layout change; it has two 20-cell rows |
| Argument text, 37 | `x86/sdk/include/shell_args.h`, `x86/sdk/lib/gbunix.c` `gb_startup_arg` | See the first defect below | `GB_START_MAX` 127 |
| Arguments, 7 and the name | kernel `syscall.h:99`; `x86/sdk/lib/process.c:41`, `:79` | `Cannot launch`. **Lower than the Game Boy**, which takes 19 | `GB_ARG_MAX` 20 |
| File name, 11 | `shell_path.h:12`, `filecopy.c:16`, `fileops.c:9`, `:83`, `ls.c:22`, `pwd.c:4`; kernel `overlay.h:15` | A longer name is refused | `GB_NAME_MAX` stays 11 (C-007b) |
| Program name in GBTop, 5 | `gbtop.c:10`, `:58` | `hwtest` shows as `hwtes` | Layout, no constant |

### Text and lists

| Limit now | Where | What the user notices | Proposed |
|---|---|---|---|
| Text file, 200 bytes | `edit.c:5`, `notes.c:15` | `File too large`; typing stops at 200 | `GB_TEXT_MAX` stays 200 for now, see below |
| One safe replace, 224 bytes | `x86/sdk/include/unistd.h`; kernel `overlay.h:23` | Nothing today; it caps the line above | `GB_REPLACE_MAX` stays, until `GB_TEXT_MAX` grows |
| Files preview, 160 bytes | `fileview.c:9` (already `GBUI_PREVIEW_MAX`) | The preview stops early | `GBUI_PREVIEW_MAX` 220: the 11 rows of 20 cells hold no more |
| Line, 128 | `ports/grep.c:17`, `:29`, `ports/uniq.c:15`, `:30`, `sort.c:38` | `grep`: `Nontext/long line`; `uniq` and `sort` stop, status 2 | `GB_TEXT_LINE_MAX` 1024 |
| Sort, 1,536 bytes and 96 lines | `sort.c:6`, `:11` | No output, status 2 | `SORT_BYTES_MAX` 16384, `SORT_LINES_MAX` 255 (the count is 8 bits) |
| `ls` columns, 128 names | `ls.c:21` | One name per line | `LS_MAX` 256: more than the 80 packed and 128 saved entries together |
| `pg` input, 4,096 bytes | `x86/user/pg.c`; 2,048 in the shared `pg.c:27` | `Out of memory` | `PG_STDIN_MAX` 32768 |
| File copy, 65,520 bytes | `filecopy.c:32` | `Copy refused`, although the PC can hold 1 MiB in RAM | `GB_COPY_MAX`, now defined as `65520u`: 1048576. One floppy save holds 485 KiB |
| File picker, 28 pages | `lib/file_picker.c:8`, `:46`, `:102` | Later files cannot be reached | `UI_PICKER_PAGES` stays 28: 252 names are enough |
| Typed input line, 71 | kernel `syscall.c:29` | `syscall: line too long`, and the line is lost | 127, and refuse the key instead (C-008e) |
| History, 32 lines | kernel `gshsvc.c:17` | Older commands are gone | Stays 32 (C-032) |

### Before a value is raised

- **`GB_START_MAX`, `GB_PATH_MAX` and `GB_LINE_MAX` must be equal.** `sh.c`
  copies its argument text into the line buffer, and `shell_path` copies a
  typed command into the path buffer, both without a length check. A larger
  source limit would overflow the buffer.
- **127 needs kernel work:** all kernel limits in the first table, the size
  assertion on the working directories in `user_ctx.c:130`, the 72-byte
  argument buffers in `process.c`, and a check of kernel stack use, because
  path buffers are locals. `vga_rub` erases one row only, so a command that
  wraps past column 80 would show twice.
- **`GB_TEXT_MAX`** cannot pass 224, because `edit` and Notes save with one
  `gb_replace_if`, nor 219, because `edit` has 220 cells for text. A useful
  PC size needs wider counters in `gbui_text` and a new `edit` layout.
- `abi-test` fails when a header value and the kernel disagree, or when one
  of these rules is broken.

### Defects found by the audit

Not fixed here; both belong to P4g and break C-008e.

- `spawn_fg` and the kernel-shell `run` accept more than 37 characters of
  argument text, but a program that reads it with `shell_args` gets only the
  first 37, without an error. G-Shell cannot reach this: its line is shorter.
- A typed input line over 71 characters is thrown away whole.

## Not divergences

Call names, G-Shell builtins, `rm`/`rename`/`mkdir`/`restore` messages,
`gb_raw_canwrite` (directories return 0), `gb_replace_if` return
codes, and `poll_key` rising-edge masks follow the Game Boy sources. An invalid `expected_len` returns
`-1`. A partial overlay write advances the descriptor by the committed
prefix. User `spawn` follows the effective overlay path: unlink hides
the program, and a replacement file is what runs after an i386 header
check. G-Shell `ls` prints `/` after a directory name, from the shared
`ls.c`. Writable `open` uses `gb_raw_openwrite`, and `O_APPEND`
re-seeks before every write. Empty factory directories except `/` and
`/home` may be renamed or removed; directory rename rewrites live CWDs.
Factory-directory restore rebinds the original path only when that
name is free, matching GBC "Never overwrite it" / conflict-free
restore. A same-parent factory-directory rename keeps children at the
new path; the original path and its children stop resolving, matching
GBC stable directory identity. Unchanged `gsh.c` has `rename PATH NAME`
and no `mv` builtin. `stream_bind` still installs the output file on
child fd 1 and borrowed fd 3, matching GBC; those two descriptors
share one overlay offset.
