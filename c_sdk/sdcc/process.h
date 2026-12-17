#ifndef GBUNIX_PROCESS_H
#define GBUNIX_PROCESS_H
/* Two-task cooperative groups. -1 means unavailable, empty, or peer live. */
#define getpid ((int (*)(void))0x3090u)
#define yield ((int (*)(void))0x308du)
#define send ((int (*)(int,int))0x3093u)
#define recv ((int (*)(void))0x3096u)
#define peer_status ((int (*)(void))0x3099u)
#endif
