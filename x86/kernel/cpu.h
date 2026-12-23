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

static inline uint32_t cpu_save_flags(void)
{
    uint32_t flags;

    __asm__ volatile ("pushfl; popl %0" : "=r"(flags) :: "memory");
    return flags;
}

static inline void cpu_restore_flags(uint32_t flags)
{
    __asm__ volatile ("pushl %0; popfl" : : "r"(flags) : "memory", "cc");
}

static inline void cpu_hlt(void)
{
    __asm__ volatile ("hlt" ::: "memory");
}

static inline void cpu_lidt(const void *desc)
{
    __asm__ volatile ("lidt %0" : : "m"(*(const char (*)[6])desc));
}

static inline uint32_t cpu_read_cr0(void)
{
    uint32_t value;
    __asm__ volatile ("mov %%cr0, %0" : "=r"(value));
    return value;
}

static inline void cpu_write_cr0(uint32_t value)
{
    __asm__ volatile ("mov %0, %%cr0" : : "r"(value) : "memory");
}

static inline uint32_t cpu_read_cr3(void)
{
    uint32_t value;
    __asm__ volatile ("mov %%cr3, %0" : "=r"(value));
    return value;
}

#endif
