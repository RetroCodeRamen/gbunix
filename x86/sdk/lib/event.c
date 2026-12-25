#include "input.h"
#include "tanux_sys.h"

int gb_input_read(unsigned int mode, gb_input_event *event)
{
    return tanux_syscall3(TANUX_SYS_INPUT_READ, (int)mode,
                          (int)(unsigned long)event, 0) < 0 ? -1 : 0;
}
