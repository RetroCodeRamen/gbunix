#ifndef TANUX_CPU_H
#define TANUX_CPU_H

#include <stdint.h>

static inline void cpu_cli(void)
{
    __asm__ volatile ("cli" ::: "memory");
}

static inline void cpu_sti(void)
{
    __asm__ volatile ("sti" ::: "memory");
}

static inline void cpu_hlt(void)
{
    __asm__ volatile ("hlt" ::: "memory");
}

static inline void cpu_lidt(const void *desc)
{
    __asm__ volatile ("lidt %0" : : "m"(*(const char (*)[6])desc));
}

#endif
