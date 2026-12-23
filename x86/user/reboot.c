/* PC-only reboot. Packed as /usr/bin/reboot. Calls ABI v0 sys_reboot. */

#include "tanux_power.h"
#include "stdio.h"

int main(void)
{
    if (tanux_reboot() < 0) {
        puts("Reboot denied");
        return 1;
    }
    return 0;
}
