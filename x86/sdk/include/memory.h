#ifndef GBUNIX_X86_MEMORY_H
#define GBUNIX_X86_MEMORY_H

/* i386 shim of c_sdk/sdcc/memory.h. PC has no GBC WRAM banks; mem_info
 * reports a single kernel bank and no workspace leases. */

int mem_info(unsigned int field);

#define MEM_FREE 0
#define MEM_KERNEL 1
#define MEM_CODE 2
#define MEM_WORKSPACE 3
#define MEM_CONTEXT 4
#define MEM_HOOK 5
#define MEM_TASK 6
#define MEM_SHELL 7
#define MEM_RESERVED 8
#define MEM_BANK_OWNER 16

#endif
