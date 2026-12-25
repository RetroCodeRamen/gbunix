/*
 * Generic VGA graphics driver: 640x480, 16 colours (mode 12h), set by
 * writing the standard VGA registers. No BIOS call.
 *
 * Text mode keeps its cells in planes 0-1 and its font in plane 2, all
 * below offset 0x2000. The picture starts at offset 0x4000 of each plane
 * (38,400 bytes, up to 0xD5FF), so neither is overwritten. The canvas
 * colours use DAC entries 16-31, so the text colours 0-15 stay loaded.
 */
#include "gfxdrv.h"
#include "io.h"

#include <stdint.h>

#define SEQ      0x3C4u
#define CRTC     0x3D4u
#define GC       0x3CEu
#define AC       0x3C0u
#define AC_READ  0x3C1u
#define MISC_W   0x3C2u
#define MISC_R   0x3CCu
#define STATUS   0x3DAu
#define DAC_INDEX 0x3C8u
#define DAC_DATA 0x3C9u

#define SEQ_N  5u
#define CRTC_N 25u
#define GC_N   9u
#define AC_N   21u

#define SCREEN_OFF 0x20u /* sequencer register 1 */
#define AC_VIDEO   0x20u /* attribute index bit: palette in use */
#define DAC_BASE   16u

#define WIDTH   640u
#define HEIGHT  480u
#define PITCH   (WIDTH / 8u)
#define START   0x4000u
#define FRAME   ((volatile uint8_t *)(0xA0000u + START))

struct vga_regs {
    uint8_t misc;
    uint8_t seq[SEQ_N];
    uint8_t crtc[CRTC_N];
    uint8_t gc[GC_N];
    uint8_t ac[AC_N];
};

static const struct vga_regs mode12 = {
    .misc = 0xE3,
    .seq = { 0x03, 0x01, 0x0F, 0x00, 0x06 },
    .crtc = { 0x5F, 0x4F, 0x50, 0x82, 0x54, 0x80, 0x0B, 0x3E, 0x00, 0x40,
              0x20, 0x00, START >> 8, START & 0xFF, 0x00, 0x00, 0xEA, 0x8C,
              0xDF, 0x28, 0x00, 0xE7, 0x04, 0xE3, 0xFF },
    .gc = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x05, 0x0F, 0xFF },
    /* 0x10 mode: graphics. 0x11 border: colour 0. 0x12: all planes. */
    .ac = { 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
            0x01, DAC_BASE, 0x0F, 0x00, 0x00 },
};

static struct vga_regs text_regs;

static void put(uint16_t port, unsigned index, uint8_t value)
{
    outb(port, (uint8_t)index);
    outb((uint16_t)(port + 1u), value);
}

static uint8_t get(uint16_t port, unsigned index)
{
    outb(port, (uint8_t)index);
    return inb((uint16_t)(port + 1u));
}

static void save_regs(struct vga_regs *r)
{
    unsigned i;

    r->misc = inb(MISC_R);
    for (i = 0; i < SEQ_N; i++)
        r->seq[i] = get(SEQ, i);
    for (i = 0; i < CRTC_N; i++)
        r->crtc[i] = get(CRTC, i);
    for (i = 0; i < GC_N; i++)
        r->gc[i] = get(GC, i);
    for (i = 0; i < AC_N; i++) {
        (void)inb(STATUS); /* next write is an index */
        outb(AC, (uint8_t)i);
        r->ac[i] = inb(AC_READ);
    }
    (void)inb(STATUS);
    outb(AC, AC_VIDEO);
}

/* Everything except turning the screen on. */
static void load_regs(const struct vga_regs *r)
{
    unsigned i;

    put(SEQ, 1, (uint8_t)(get(SEQ, 1) | SCREEN_OFF));
    put(SEQ, 0, 0x01); /* hold the sequencer while the clock changes */
    outb(MISC_W, r->misc);
    put(SEQ, 1, (uint8_t)(r->seq[1] | SCREEN_OFF));
    for (i = 2; i < SEQ_N; i++)
        put(SEQ, i, r->seq[i]);
    put(SEQ, 0, 0x03);
    put(CRTC, 0x11, (uint8_t)(get(CRTC, 0x11) & 0x7Fu)); /* unlock 0-7 */
    for (i = 0; i < CRTC_N; i++)
        put(CRTC, i, r->crtc[i]);
    for (i = 0; i < GC_N; i++)
        put(GC, i, r->gc[i]);
    for (i = 0; i < AC_N; i++) {
        (void)inb(STATUS);
        outb(AC, (uint8_t)i);
        outb(AC, r->ac[i]);
    }
    (void)inb(STATUS);
    outb(AC, AC_VIDEO);
}

static void vga12_enter(const uint32_t *rgb)
{
    unsigned i;

    save_regs(&text_regs);
    load_regs(&mode12);
    outb(DAC_INDEX, DAC_BASE);
    for (i = 0; i < GFX_COLORS; i++) {
        outb(DAC_DATA, (uint8_t)((rgb[i] >> 18) & 0x3Fu));
        outb(DAC_DATA, (uint8_t)((rgb[i] >> 10) & 0x3Fu));
        outb(DAC_DATA, (uint8_t)((rgb[i] >> 2) & 0x3Fu));
    }
}

static void vga12_show(void)
{
    put(SEQ, 1, mode12.seq[1]);
}

static void vga12_leave(void)
{
    load_regs(&text_regs);
    put(SEQ, 1, text_regs.seq[1]);
}

static void vga12_fill(unsigned color)
{
    unsigned plane;
    unsigned i;

    for (plane = 0; plane < 4u; plane++) {
        volatile uint32_t *out = (volatile uint32_t *)FRAME;
        uint32_t bits = (color >> plane) & 1u ? 0xFFFFFFFFu : 0u;

        put(SEQ, 2, (uint8_t)(1u << plane));
        for (i = 0; i < PITCH * HEIGHT / 4u; i++)
            out[i] = bits;
    }
}

/* A cell is exactly SCALE bytes wide and starts on a byte, so whole bytes
 * are written, one plane at a time. */
static void vga12_cell(unsigned x, unsigned y, const uint8_t *px,
                       unsigned scale)
{
    uint32_t wide = (1u << scale) - 1u; /* one pixel, SCALE bits */
    unsigned plane;
    unsigned row;
    unsigned i;
    unsigned j;

    for (plane = 0; plane < 4u; plane++) {
        volatile uint8_t *out = FRAME + y * PITCH + x / 8u;

        put(SEQ, 2, (uint8_t)(1u << plane));
        for (row = 0; row < 8u; row++) {
            uint32_t bits = 0;

            for (i = 0; i < 8u; i++) {
                bits <<= scale;
                if ((px[row * 8u + i] >> plane) & 1u)
                    bits |= wide;
            }
            for (j = 0; j < scale; j++) {
                for (i = 0; i < scale; i++)
                    out[i] = (uint8_t)(bits >> (8u * (scale - 1u - i)));
                out += PITCH;
            }
        }
    }
}

const struct gfx_driver gfx_vga12 = {
    .name = "vga12",
    .width = WIDTH,
    .height = HEIGHT,
    .enter = vga12_enter,
    .show = vga12_show,
    .leave = vga12_leave,
    .fill = vga12_fill,
    .cell = vga12_cell,
};
