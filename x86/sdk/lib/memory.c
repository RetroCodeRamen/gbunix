#include "memory.h"
#include "tanux_sys.h"

int mem_info(unsigned int field)
{
    return tanux_syscall3(TANUX_SYS_MEM_INFO, (int)field, 0, 0);
}
