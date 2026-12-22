#ifndef TANUX_LOADER_H
#define TANUX_LOADER_H

#include <stdint.h>

/*
 * P3c i386 program loader. Reads an architecture-tagged GBX image from
 * the ramdisk, maps it at a fixed user base, and runs it as PID 2.
 * See x86/docs/ABI-X86.md.
 */

#define GBX_I386_MAGIC0     'G'
#define GBX_I386_MAGIC1     'B'
#define GBX_I386_MAGIC2     'X'
#define GBX_I386_ABI        1u
#define GBX_ARCH_SM83       0x53u
#define GBX_ARCH_I386       0x86u
#define GBX_I386_HDR        20u
#define GBX_SM83_ABI        5u

#define USER_IMAGE_BASE     0x08000000u
#define USER_IMAGE_MAX      65536u
#define USER_STACK_BASE     0x08010000u
#define USER_STACK_BYTES    16384u

/* Load and run NAME with optional argument text. Collects PID 2 afterwards. */
int loader_run(const char *name, const char *args);

#endif
