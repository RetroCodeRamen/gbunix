#ifndef GBUNIX_MEMORY_H
#define GBUNIX_MEMORY_H
/* SDCC call(0): 4 KiB WRAM pages accessed by bounded copies. */
#define mem_info ((int (*)(unsigned int))0x30c6u)
#define bank_alloc ((int (*)(void))0x30c9u)
#define bank_free ((int (*)(unsigned int))0x30ccu)
#define bank_read ((int (*)(unsigned int,unsigned int,void *,unsigned int))0x30cfu)
#define bank_write ((int (*)(unsigned int,unsigned int,const void *,unsigned int))0x30d2u)
#define MEM_FREE 0
#define MEM_KERNEL 1
#define MEM_CODE 2
#define MEM_WORKSPACE 3
#define MEM_CONTEXT 4
#define MEM_HOOK 5
#define MEM_TASK 6
#define MEM_SHELL 7
#define MEM_RESERVED 8
#define MEM_BANK5_OWNER 8
#define MEM_STACK_MARGIN 9
#define MEM_BANK2_OWNER 10
#define MEM_BANK3_OWNER 11
#define MEM_BANK4_OWNER 12
#define MEM_STACK_PEAK 14
#define MEM_STACK_HEADROOM 15
/* mem_info(MEM_BANK_OWNER+b): first executable logical PID in WRAM bank b (0..7), or lease owner,
   0 if none. Enumerate PROC_BANK to find all co-residents. Owner fields 8 and 10..12 also
   return PIDs. */
#define MEM_BANK_OWNER 16
#endif
