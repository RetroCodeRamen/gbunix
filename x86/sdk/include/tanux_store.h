#ifndef TANUX_STORE_SDK_H
#define TANUX_STORE_SDK_H

/* PC-only store query. See x86/docs/ABI-X86.md store_info.
 * Fields: 0 mode (1 fast, 2 live).
 * Failure returns -1 (C-004b). */

#define TANUX_STORE_MODE 0

#define TANUX_STORE_MODE_FAST 1
#define TANUX_STORE_MODE_LIVE 2

int tanux_store_info(int field);

#endif
