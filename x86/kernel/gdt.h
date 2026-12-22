#ifndef TANUX_GDT_H
#define TANUX_GDT_H

#include <stdint.h>

/* Flat protected-mode selectors (RPL 0). */
#define GDT_KERNEL_CS 0x08u
#define GDT_KERNEL_DS 0x10u
/* User selectors: index | RPL=3 */
#define GDT_USER_CS   0x1Bu
#define GDT_USER_DS   0x23u
#define GDT_TSS_SEL   0x28u

/*
 * P2b/P2c: expand the early three-entry boot GDT with ring-3 code/data and a
 * single 386 TSS that supplies SS0/ESP0 for controlled privilege changes
 * (returning diagnostic and terminal exit). Not a process table, scheduler,
 * or general syscall ABI.
 */
int gdt_init(void);
uint32_t gdt_tss_esp0(void);

#endif
