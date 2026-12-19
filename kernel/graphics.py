"""Foreground CGB graphics. Bank 0 font and the console map are never written.

The native boundary has the timer enabled, including standalone programs.
No kernel yield, mapper change or nested service while a VRAM bank is selected.
"""
def build_graphics(g):
    globals().update(g)

    def owner():
        call('terminal_owner'); jc('sd_fail')
        hl(4); emit(0x39)  # SP+2, SDCC call(0)

    def byte(reg):
        emit(0x2a, reg, 0x2a, 0xb7); jnz('sd_fail')

    def source(tag):
        # BC low byte holds the transfer length. Reject the entire request
        # before any write unless [pointer,pointer+length) lies in D000..DFFF.
        emit(0x2a,0x66,0x6f,0x7c); cp(0xd0); jc('sd_fail')
        cp(0xe0); jnc('sd_fail')
        emit(0x7d,0x81,0x7c,0xce,0); cp(0xe0); jc(tag)
        # An end at E000 is legal. Recheck the low byte on page crossing.
        emit(0x7d,0x81); jnz('sd_fail')
        label(tag)

    # Up to eight consecutive tiles, 16 bytes each, at 8000h in VBK 1.
    label('service_sd_tiles'); owner(); byte(0x47); byte(0x4f)
    emit(0x79,0x3d); cp(8); jnc('sd_fail')
    emit(0x80); jc('sd_fail')
    emit(0x78,0xcb,0x37,0x57,0xe6,0xf0,0x5f,0x7a,0xe6,15,0xf6,0x80,0x57)
    emit(0x79,0xcb,0x37,0x4f); source('gfx_tile_ptr')
    ld(1); ldhput(0x4f)
    label('gfx_upload'); emit(0x2a,0x47); call('gfx_store')
    emit(0x13,0x0d); jnz('gfx_upload'); jp('gfx_done')

    # One visible row span of interleaved (tile, attribute) bytes at 9C00h.
    label('service_sd_tile_row'); owner(); byte(0x47); byte(0x5f); byte(0x4f)
    emit(0x78); cp(18); jnc('sd_fail')
    emit(0x7b); cp(20); jnc('sd_fail')
    emit(0x79,0x3d); cp(20); jnc('sd_fail')
    emit(0x83); cp(20); jnc('sd_fail')
    # DE = 9C00 + 32*y + x. Five rotates put the high bits in A[1:0].
    emit(0x78,0x0f,0x0f,0x0f,0x57,0xe6,0xe0,0xb3,0x5f)
    emit(0x7a,0xe6,3,0xf6,0x9c,0x57,0x79,0x87,0x4f); source('gfx_row_ptr')
    label('gfx_cell')
    zero(); ldhput(0x4f); emit(0x2a,0x47); call('gfx_store')
    ld(1); ldhput(0x4f); emit(0x2a,0xe6,0x6f,0x47); call('gfx_store')
    emit(0x13,0x0d,0x0d); jnz('gfx_cell')
    label('gfx_done'); zero(); ldhput(0x4f); de(0); ret()

    # B -> (DE). Keep the timer out of the STAT-to-store window. A pending
    # interrupt can run after RET, before the next byte. Never disable LCD.
    label('gfx_store'); emit(0xf3)
    label('gfx_safe'); ldhget(0x41); emit(0xe6,2); jnz('gfx_safe')
    emit(0x78,0x12,0xfb); ret()

    label('service_sd_gfx_show'); owner(); byte(0x47)
    emit(0x78); cp(2); jnc('sd_fail')
    emit(0x87,0x87,0x87,0x47)
    ldhget(0x40); emit(0xe6,0x80); jz('sd_fail')
    label('gfx_blank'); ldhget(0x44); cp(144); jc('gfx_blank')
    cp(153); jnc('gfx_blank')
    ldhget(0x40); emit(0xe6,0xf5,0xb0); ldhput(0x40); de(0); ret()


def build_pointer(g):
    globals().update(g)
    def owner():
        call('terminal_owner'); jc('sd_fail'); hl(2); emit(0x39)
    def byte(reg):
        emit(0x2a, reg, 0x2a, 0xb7); jnz('sd_fail')
    # Present an 8x8 object at pixel coordinates and sample held buttons.
    # Mask only the short OAM transaction, never the wait for a new frame.
    label('sd_pointer'); owner(); byte(0x47); byte(0x4f)
    call('pointer_validate'); jc('sd_fail')
    call('pointer_present'); jp('sd_result')
    label('pointer_validate')
    emit(0x78); cp(160); jnc('pointer_invalid')
    emit(0x79); cp(144); jnc('pointer_invalid')
    ldhget(0x40); emit(0xe6,0x88); cp(0x88); jnz('pointer_invalid')
    zero();ret()
    label('pointer_invalid');emit(0x37);ret()
    label('pointer_present')
    label('pointer_frame'); call('stdin_frame'); emit(0xf3)
    ldhget(0x44); cp(144); jc('pointer_retry'); cp(152); jnc('pointer_retry')
    hl(0xfe00); emit(0x79,0xc6,16,0x22,0x78,0xc6,8,0x22)
    ld(255); emit(0x22); ld(8); emit(0x77)
    ldhget(0x40); emit(0xf6,2); ldhput(0x40); emit(0xfb)
    label('pointer_sample'); call('input_sample'); ret()
    label('pointer_retry'); emit(0xfb); jp('pointer_frame')
