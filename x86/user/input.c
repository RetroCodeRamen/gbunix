/* PC-only input report. Packed as /usr/bin/input.
 * Prints the PC input set from /etc/input.conf and the current
 * compatibility map of keys onto Game Boy buttons. */

#include "stdio.h"
#include "tanux_input.h"

int main(void)
{
    int set = tanux_input_info(TANUX_INPUT_SET);
    int map = tanux_input_info(TANUX_INPUT_MAP);

    if (set < 0 || map < 0) {
        puts("Input failed");
        return 2;
    }
    if (set == TANUX_INPUT_SET_KEYBOARD)
        puts("set keyboard");
    else {
        puts("Input failed");
        return 2;
    }
    if (map == TANUX_INPUT_MAP_BUTTONS)
        puts("map buttons");
    else {
        puts("Input failed");
        return 2;
    }
    return 0;
}
