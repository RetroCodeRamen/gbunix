#include "tanux_power.h"
#include "tanux_sys.h"

int tanux_reboot(void)
{
    int rc = tanux_syscall3(TANUX_SYS_REBOOT, 0, 0, 0);

    /* C-004b: collapse kernel errno to the public C result. */
    return rc < 0 ? -1 : 0;
}

int tanux_poweroff(void)
{
    int rc = tanux_syscall3(TANUX_SYS_POWEROFF, 0, 0, 0);

    return rc < 0 ? -1 : 0;
}
