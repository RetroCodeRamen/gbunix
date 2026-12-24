#ifndef TANUX_INPUT_SDK_H
#define TANUX_INPUT_SDK_H

/* PC-only input query. See x86/docs/ABI-X86.md input_info.
 * Fields: 0 set (1 keyboard), 1 map (1 buttons).
 * Failure returns -1 (C-004b). */

#define TANUX_INPUT_SET 0
#define TANUX_INPUT_MAP 1

#define TANUX_INPUT_SET_KEYBOARD 1
#define TANUX_INPUT_MAP_BUTTONS  1

int tanux_input_info(int field);

#endif
