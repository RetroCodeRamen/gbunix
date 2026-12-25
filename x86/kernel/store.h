#ifndef TANUX_STORE_H
#define TANUX_STORE_H

#include <stdint.h>

/*
 * PC floppy-mode state (C-010d, C-036c, C-039). /etc/store.conf holds
 * mode=fast or mode=live. A missing or invalid file uses fast, the
 * owner default. Only fast mode is built (save.c); mode=live is accepted,
 * works as fast, and says so at the start and in /usr/bin/store.
 */

#define STORE_MODE_FAST 1u
#define STORE_MODE_LIVE 2u

#define STORE_FIELD_MODE    0u
#define STORE_FIELD_CHANGED 1u /* 1 when files differ from the saved copy */

void store_init(void);
void store_reload(void);
unsigned store_mode(void);
int store_info(uint32_t field);

#endif
