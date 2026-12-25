#include "canvas.h"
#include "cpu.h"
#include "idt.h"
#include "io.h"
#include "kbd.h"
#include "pic.h"
#include "pit.h"
#include "sched.h"
#include "serial.h"
#include "syscall.h"
#include "user_ctx.h"
#include "user_probe.h"
#include "vga.h"

#include <stdint.h>

#define QEMU_DEBUG_EXIT 0xF4
#define SMOKE_FAIL 0x11

#define IDT_COUNT 256
#define IDT_GATE  0x8E /* present, ring 0, 32-bit interrupt gate */
#define IDT_GATE_USER 0xEE /* present, ring 3, 32-bit interrupt gate */

struct idt_entry {
    uint16_t off_lo;
    uint16_t sel;
    uint8_t  zero;
    uint8_t  flags;
    uint16_t off_hi;
} __attribute__((packed));

struct idt_ptr {
    uint16_t limit;
    uint32_t base;
} __attribute__((packed));

extern uint32_t isr_stub_table[IDT_COUNT];
extern uint32_t *isr_frame_ptr;

struct irq_frame {
    uint32_t edi, esi, ebp, esp_dummy;
    uint32_t ebx, edx, ecx, eax;
    uint32_t vector;
    uint32_t error;
    uint32_t eip;
    uint32_t cs;
    uint32_t eflags;
    uint32_t user_esp;
    uint32_t user_ss;
};

static struct idt_entry idt[IDT_COUNT];
static struct idt_ptr idtr;
static volatile int allow_breakpoint;
static volatile int breakpoint_seen;

static const char *exception_name(uint32_t vec)
{
    static const char *names[32] = {
        "divide", "debug", "nmi", "breakpoint",
        "overflow", "bound", "invalid-opcode", "device",
        "double-fault", "coproc-overrun", "invalid-tss", "segment",
        "stack", "gp", "page", "reserved",
        "x87", "alignment", "machine-check", "simd",
        "virtualization", "control-protection", "reserved", "reserved",
        "reserved", "reserved", "reserved", "reserved",
        "reserved", "vmm", "security", "reserved"
    };

    if (vec < 32)
        return names[vec];
    return "interrupt";
}

static void panic_halt(const char *why)
{
    cpu_cli();
    serial_puts("exc: fatal ");
    serial_puts(why);
    serial_puts("\n");
    canvas_hide();
    vga_puts("exc: fatal ");
    vga_puts(why);
    vga_puts("\n");
    serial_puts("SMOKE:FAIL\n");
    vga_puts("SMOKE:FAIL\n");
    outb(QEMU_DEBUG_EXIT, SMOKE_FAIL);
    for (;;)
        cpu_hlt();
}

static void set_gate(unsigned vec, uint32_t handler)
{
    idt[vec].off_lo = (uint16_t)(handler & 0xFFFF);
    idt[vec].sel = 0x08;
    idt[vec].zero = 0;
    idt[vec].flags = IDT_GATE;
    idt[vec].off_hi = (uint16_t)((handler >> 16) & 0xFFFF);
}

void idt_init(void)
{
    unsigned i;

    allow_breakpoint = 0;
    breakpoint_seen = 0;
    for (i = 0; i < IDT_COUNT; i++)
        set_gate(i, isr_stub_table[i]);
    /* Public syscall gate: always DPL 3. Vector 0x30 stays DPL 0 until armed. */
    idt_set_user_gate(SYS_VECTOR, 1);

    idtr.limit = (uint16_t)(sizeof idt - 1);
    idtr.base = (uint32_t)(uintptr_t)idt;
    cpu_lidt(&idtr);
}

void idt_arm_breakpoint_test(void)
{
    allow_breakpoint = 1;
    breakpoint_seen = 0;
}

int idt_breakpoint_seen(void)
{
    return breakpoint_seen;
}

void idt_set_user_gate(unsigned vec, int enabled)
{
    if (vec >= IDT_COUNT)
        return;
    idt[vec].flags = enabled ? IDT_GATE_USER : IDT_GATE;
}

void isr_dispatch(uint32_t vector, uint32_t error)
{
    uint8_t irq;

    if (vector == USER_PROBE_VECTOR) {
        (void)error;
        /* P2f context: returning diagnostic fd write, then explicit exit.
         * P2c probe keeps returning+terminal. Gate remains diagnostic-only. */
        if (user_ctx_running()) {
            if (user_ctx_on_trap() != 0)
                panic_halt("user-ctx-trap");
            return;
        }
        /* 0 = returning service (iret to ring 3); terminal path does not return. */
        if (user_probe_on_trap() != 0)
            panic_halt("unarmed-user-probe");
        return;
    }

    if (vector == SYS_VECTOR) {
        (void)error;
        if (user_ctx_running()) {
            if (user_ctx_on_syscall() != 0)
                panic_halt("user-syscall");
            return;
        }
        panic_halt("unarmed-syscall");
    }

    if (vector == 3 && allow_breakpoint) {
        breakpoint_seen = 1;
        allow_breakpoint = 0;
        return;
    }

    if (vector < 32) {
        if (user_ctx_running()) {
            /* Ring-3 fault: recover to kernel; pages free immediately, identity held. */
            if (user_ctx_on_fault(vector, error) != 0)
                panic_halt(exception_name(vector));
            return;
        }
        serial_puts("exc: ");
        serial_puts(exception_name(vector));
        serial_puts(" err=");
        serial_puthex32(error);
        serial_puts("\n");
        panic_halt(exception_name(vector));
    }

    if (vector >= PIC_MASTER_OFFSET && vector < PIC_SLAVE_OFFSET + 8) {
        irq = (uint8_t)(vector - PIC_MASTER_OFFSET);
        if (pic_is_spurious(irq)) {
            if (irq == 15)
                pic_eoi(2); /* cascade still reached the master */
            return;
        }
        if (irq == 0) {
            int from_user = 0;
            struct irq_frame *f = (struct irq_frame *)isr_frame_ptr;

            pit_on_irq();
            pic_eoi(irq);
            if (f != 0 && (f->cs & 3u) == 3u)
                from_user = 1;
            sched_on_tick(from_user);
            return;
        }
        if (irq == 1 || irq == 12)
            kbd_on_irq();
        pic_eoi(irq);
        return;
    }

    panic_halt("unexpected-vector");
}
