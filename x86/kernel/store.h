#ifndef TANUX_STORE_H
#define TANUX_STORE_H

#include <stdint.h>

/*
 * PC floppy-mode state (C-010d, C-036c, C-039). /etc/store.conf holds
 * mode=fast or mode=live. A missing or invalid file uses fast, the
 * owner default. Overlay writes stay in RAM until floppy write-back
 * lands; this slice only keeps the applied mode.
 */

#define STORE_MODE_FAST 1u
#define STORE_MODE_LIVE 2u

#define STORE_FIELD_MODE 0u

void store_init(void);
void store_reload(void);
unsigned store_mode(void);
int store_info(uint32_t field);

#endif
