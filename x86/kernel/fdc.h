#ifndef TANUX_FDC_H
#define TANUX_FDC_H

#include <stdint.h>

/*
 * Boot floppy driver: drive A, 1.44 MB, DMA channel 2. It polls the
 * controller and times itself on PIT channel 0, so it also works inside
 * the timer interrupt (Ctrl+Alt+Del) and with interrupts off.
 */

#define FDC_TRACK 18u /* sectors per track */

#define FDC_OK     0
#define FDC_FAIL   1
#define FDC_WP     2 /* write-protected */
#define FDC_NODISK 3

/* Reset the controller, start the motor and find track 0. */
int fdc_begin(void);
void fdc_end(void);

/* Read or write N sectors that lie on one track. PHYS is identity mapped,
 * below 16 MB, and the transfer must not cross a 64 KiB line. */
int fdc_rw(uint32_t lba, unsigned n, uint32_t phys, int write);

void fdc_delay(uint32_t ms);

#endif
