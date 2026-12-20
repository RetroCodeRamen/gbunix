;; GB/UNIX SDCC startup module (V11 M2, GBX5 relocatable images).
;; Linked first, so _gb_start is the image entry (offset 0). Every address
;; in an image comes from the linker; the C bridges below are ordinary
;; symbols, so their callers carry linker relocation records instead of the
;; old fixed D010/D020/D030 literals. Syscall gates (30xx) are absolute.
	.module	crt0
	.globl	_main
	.globl	_gb_puts
	.globl	_gb_putc
	.globl	_gb_getchar
	.area	_CODE
_gb_start::
	call	_main
	ld	a, e
	ret
;; void gb_puts(const char *) -- __sdcccall(0), argument at SP+2.
_gb_puts:
	ld	hl, #2
	add	hl, sp
	ld	a, (hl+)
	ld	h, (hl)
	ld	l, a
	call	0x3018
	ret
;; void gb_putc(unsigned int)
_gb_putc:
	ld	hl, #2
	add	hl, sp
	ld	a, (hl)
	call	0x3015
	ret
;; int gb_getchar(void): 0..255, or -1 at end of input (carry).
_gb_getchar:
	call	0x3042
	jr	c, 00001$
	ld	e, a
	ld	d, #0
	ret
00001$:
	ld	de, #0xffff
	ret
;; SDCC indirect-call helper: call through a function pointer in HL.
	.globl	___sdcc_call_hl
___sdcc_call_hl:
	jp	(hl)
