#include "tanux_input.h"
#include "tanux_sys.h"

int tanux_input_info(int field)
{
    int rc = tanux_syscall3(TANUX_SYS_INPUT, field, 0, 0);

    /* C-004b: collapse kernel errno to the public C result. */
    return rc < 0 ? -1 : rc;
}
