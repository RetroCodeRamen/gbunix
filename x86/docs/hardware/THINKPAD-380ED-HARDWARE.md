# ThinkPad 380ED hardware notes (from IBM/Lenovo driver packages)

Source: public IBM/Lenovo driver downloads listed at
https://download.lenovo.com/lenovo/content/ddfm/380.html (fetched 2026-12-23).
Only facts (chip names, IDs, modes) are recorded here. No IBM, NeoMagic or
Crystal driver code or binaries are copied into TanuX; drivers are written from
datasheets and hardware probing.

| Part | Identified as | Evidence | Confidence |
|---|---|---|---|
| Video | NeoMagic MagicGraph 128XD (NM2160), PCI vendor 0x10C8 device 0x0004; IBM subsystem IDs 0x00BA1014 / 0x01641014 | Win95/98 video driver vftpi89m (NMGC.INF), readme "Video Features(NM2160)" | High for the chip family; the exact subsystem ID of this machine is unconfirmed |
| Video modes in the IBM driver | 8-bit 640x480, 800x600 (default), 1024x768 | NMGC.INF mode list | Panel is likely 800x600; confirm on the machine |
| VESA BIOS | VBE modes such as 102h (800x600x16) present | video readme notes on mode 102h | Medium |
| Audio | Crystal PnP audio (CS4232-compatible family): ISA PnP IDs CSC0000 codec (WSS), CSC0001 joystick, CSC0003 MPU-401, CSC0004 IDE, CSC0010 control registers; Sound Blaster compatibility | Win95 audio driver aftprw95 (cwdaudio.inf) | High for PnP IDs; the exact part number (CS4237B/CS4239) is unconfirmed |
| PC Card | 16-bit PC Card controller (Phoenix CardSoft/CardWizard 5.02.17 for 380E/380ED) | pcs38dos / pcw38w31 readmes | Controller chip not identified |
| BIOS | IBM I1ET49WW (1.14) is the last update; 1.04 added "a new revision of video chip" | spsdi149 readme | High |
| Infrared | IBM infrared drivers for the 380 series | irtprdwo | Chip not identified |

Still to confirm on the real machine (hwtest hardware report): full PCI device
list, PCI subsystem IDs, the VBE mode list and panel size, APM version, the
e820 memory map, ISA PnP devices, the PC Card controller and the IDE controller.

Plan (owner direction 2026-12-23): two driver tiers. The generic tier always
works (VGA, VESA BIOS, PS/2, BIOS floppy, ATA PIO, APM, 16550): QEMU and
modern machines. The machine-specific tier loads only when the probe finds
the exact chip (e.g. NM2160 video at native 800x600, Crystal WSS audio) and
falls back to generic if it fails.
