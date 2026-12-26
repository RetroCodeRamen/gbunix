# TanuX screenshot archive

TanuX was called GB/UNIX before 0.7.4; folders keep the version they were captured for. Game Boy folders hold native 160×144 PNG captures of actual Game Boy Color emulation (PyBoy); `pc/` holds QEMU frames: the 640×400 VGA boot splash, 720×400 text-mode screens and 640×480 desktop screens. The README gallery is refreshed for every minor release; previous captures remain here.

| Build | Gallery |
|---|---|
| 0.5.2 | [Six screenshots and capture manifest](0.5.2/) |
| 0.5.4 | [GBTop 0.4 screenshot and capture manifest](0.5.4/) |
| 0.6.0 | [Ten screenshots and capture manifest](0.6.0/) |
| 0.6.5 | [WRAM inventory and GBTop 0.6](0.6.5/) |
| 0.7.0 – 0.7.4 | [0.7.0](0.7.0/), [0.7.1](0.7.1/), [0.7.2.1](0.7.2.1/), [0.7.2.2](0.7.2.2/), [0.7.3](0.7.3/), [0.7.4](0.7.4/): Desk, Paint, Files, GBUI and GBTop |
| TanuX splash | [Game Boy boot splash](tanux/) |
| PC edition, 0.7.4.3 (P4f3), 640×480 | [Desk](pc/desk.png), [Files](pc/files.png) |
| PC edition (0.7.4.2 development, P4c2j) | [Boot splash, G-Shell, files and /etc, text tools, the manual in pg, /usr/bin](pc/) |

## Capture procedure

With PyBoy 2.9.0 installed (including its NumPy dependency), run from the repository root:

```sh
python tools/capture_screenshots.py --version 0.6.0
```

The tool uses a temporary copy of the release ROM and demo battery save, enters commands through the emulated joypad, and writes actual rendered RGB frames. It does not require Pillow. The current scenarios are tailored to 0.6.0; adapt them for each future minor milestone. Review the outputs and update the README image links before tagging that release. The JSON manifest records input and image hashes. No original save is modified.

See the release checklist in [ROADMAP.md](../ROADMAP.md).

- [0.6.6 integrated self-test](0.6.6/hwtest.png) — actual normal ROM capture.
