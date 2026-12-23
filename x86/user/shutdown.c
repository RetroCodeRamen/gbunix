/* PC-only shutdown. Packed as /usr/bin/shutdown. Calls ABI v0 sys_poweroff. */

#include "tanux_power.h"
#include "stdio.h"

int main(void)
{
    if (tanux_poweroff() < 0) {
        puts("Shutdown denied");
        return 1;
    }
    return 0;
}
