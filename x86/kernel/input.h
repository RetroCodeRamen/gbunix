#ifndef TANUX_INPUT_H
#define TANUX_INPUT_H

#include <stdint.h>

/*
 * Per-platform input state (C-012, C-039). The PC input set is the
 * keyboard. /etc/input.conf holds set=keyboard. Game Boy button bits
 * stay a temporary compatibility map until a later rollback slice.
 */

#define INPUT_SET_KEYBOARD 1u
#define INPUT_MAP_BUTTONS  1u

#define INPUT_FIELD_SET 0u
#define INPUT_FIELD_MAP 1u

void input_init(void);
void input_reload(void);
int input_info(uint32_t field);

#endif
