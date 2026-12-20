"""One supervised, two-ended foreground byte stream. All addresses fixed WRAM."""
from kernel.state import (CURRENT_PID, GROUP_ACTIVE, TERMINAL_PID,
                          STREAM_BASE, PIPE_BUFFER, STREAM_CACHE)
from kernel import proctable as T
WR,RD,IN,OUT,HEAD,COUNT,BYTE,FIRST,LAST=range(STREAM_BASE,STREAM_BASE+9)
SOURCE=STREAM_BASE+9
SINK=SOURCE+4
POS=SINK+4
LEFT=POS+1
CAP=64
READ_WAIT=10
WRITE_WAIT=11

def build_streams(g):
    # Kernel builder exports COUNT for directory lookup. Keep stream fields local.
    ring_count=COUNT
    for name in ('hl','bc','emit','zero','put','get','de','ld','label','call','jp','jz','jnz',
                 'jc','jnc','cp','ret','FDS','ROOT','VIEW_TOTAL','PARENT','IDX','CWD'):
        globals()[name]=g[name]
    directory_count=g['COUNT']
    label('stream_reset')
    hl(STREAM_BASE); emit(0x06,LEFT+1-STREAM_BASE); jp('patchcloseloop')

    # bind(writer PID or 0, foreground PID, input raw fd or -1, output fd or -1).
    # Both children must be staged and therefore unable to run. Validate everything before publishing routes.
    label('sd_bind')
    get(GROUP_ACTIVE); emit(0xb7); jz('sd_fail')
    for field in (WR,RD,IN,OUT):
        get(field); emit(0xb7); jnz('sd_fail')
    # Endpoints are PIDs of the caller's own unstarted children; the route
    # stores their descriptors. A PID of 0 means no writer stage.
    for off,bank in [(2,FIRST),(4,LAST)]:
        hl(off); emit(0x39,0x5e,0x23,0x56)
        if bank==FIRST:
            zero(); put(bank); emit(0x7a,0xb3); jz('no_writer')
        call('pid_lookup'); jc('sd_fail'); emit(0xb7); jz('sd_fail')
        emit(0x47,0x3c); put(bank); emit(0x4f); get(TERMINAL_PID); emit(0xb9)
        if bank==FIRST: jz('sd_fail')
        else: jnz('sd_fail')
        emit(0x78); T.at(emit,T.PARENTS); get(CURRENT_PID); emit(0xbe); jnz('sd_fail')
        emit(0x78); T.at(emit,T.STATE); emit(0x7e); cp(T.S_STAGED); jnz('sd_fail')
        if bank==FIRST: label('no_writer')
    for off,dest,suffix in [(6,SOURCE,'in'),(8,SINK,'out')]:
        zero(); put(dest)
        hl(off); emit(0x39,0x2a,0x47,0x7e,0xb7); jz('bind_fd_'+suffix)
        cp(255); jnz('sd_fail'); emit(0x78); cp(255); jnz('sd_fail')
        jp('bind_next_'+suffix)
        label('bind_fd_'+suffix); call('fdget'); jc('sd_fail')
        de(dest); emit(0x06,4); call('context_copy')
        label('bind_next_'+suffix)
    zero(); put(HEAD); put(ring_count); put(LEFT)
    get(FIRST); emit(0xb7); jz('single_stage')
    put(WR); get(LAST); put(RD); jp('bind_files')
    label('single_stage'); get(LAST); put(FIRST)
    label('bind_files'); get(SOURCE); emit(0xb7); jz('bind_output')
    get(FIRST); put(IN)
    label('bind_output'); get(SINK); emit(0xb7); jz('bind_ok')
    get(LAST); put(OUT)
    # Commit only after both endpoints and descriptors have validated. The
    # fixed-ROM IRQ cannot preempt this mapped-ROM kernel transaction.
    label('bind_ok'); get(FIRST); emit(0x3d); T.at(emit,T.STATE); emit(0x36,T.S_NEW)
    get(LAST); emit(0x3d); T.at(emit,T.STATE); emit(0x36,T.S_NEW); de(0); ret()

    # Materialize duplicates once before entry, independent of the parent's
    # descriptor lifetime. From here ordinary context saves own their offsets.
    label('stream_install')
    for owner,src,fd in [(IN,SOURCE,2),(OUT,SINK,3)]:
        get(owner); emit(0x47); get(CURRENT_PID); emit(0xb8); jnz('skip_fd_'+str(fd))
        hl(src); de(FDS+fd*4); emit(0x06,4); call('context_copy')
        label('skip_fd_'+str(fd))
    ret()

    # Exit, kill and orphan cleanup run with IME off. Remove PID associations
    # before reuse and wake the other end even if the final buffer was full.
    label('stream_release'); emit(0xf5)
    for owner,other,wake in [(WR,RD,'wake_reader'),(RD,WR,'wake_writer'),(IN,None,None),(OUT,None,None)]:
        emit(0xf1,0xf5,0x47); get(owner); emit(0xb8); jnz('keep_'+str(owner))
        zero(); put(owner)
        if owner==IN: put(LEFT)
        if other: call(wake)
        label('keep_'+str(owner))
    emit(0xf1); ret()

    for name,field,state in [('wake_reader',RD,READ_WAIT),('wake_writer',WR,WRITE_WAIT)]:
        label(name); get(field); emit(0xb7,0xc8,0x3d); T.at(emit,T.STATE)
        emit(0x7e); cp(state); emit(0xc0,0x36,2); ret()

    # The only scheduling edges are empty/full waits. No file operation,
    # hook, mapper change or scratch-resident byte can span a suspension.
    label('stream_get'); get(CURRENT_PID); emit(0xb7); jz('stdin_terminal')
    emit(0x47); get(RD); emit(0xb8); jz('pipe_get')
    get(IN); emit(0xb8); jnz('stdin_terminal')
    # One redirected input at a time. Only the matching PID consumes
    # this cache. Endpoints and new bindings invalidate unread bytes.
    get(LEFT); emit(0xb7); jnz('file_take')
    bc(0x0220); hl(STREAM_CACHE); call('sys_read'); jc('stream_io_error')
    emit(0xb7); jz('stream_eof'); cp(33); jnc('stream_io_error')
    put(LEFT); zero(); put(POS)
    label('file_take'); hl(LEFT); emit(0x35)
    get(POS); emit(0x5f,0x16,0,0x3c); put(POS)
    hl(STREAM_CACHE); emit(0x19,0x7e,0xb7); ret()
    label('pipe_get'); get(ring_count); emit(0xb7); jnz('pipe_take')
    get(WR); emit(0xb7); jz('stream_eof')
    ld(READ_WAIT); call('stream_sleep'); jp('pipe_get')
    label('stream_eof'); ld(255); emit(0x37); ret()
    label('pipe_take'); get(HEAD); emit(0x5f,0x16,0,0x3c,0xe6,CAP-1); put(HEAD)
    hl(PIPE_BUFFER); emit(0x19,0x7e,0xf5); hl(ring_count); emit(0x35)
    call('wake_writer'); emit(0xf1,0xb7); ret()

    # CH is the fixed terminal hook byte. Preserve the outgoing byte on
    # the process stack if the writer has to suspend.
    label('stream_put'); get(CURRENT_PID); emit(0x47)
    get(WR); emit(0xb8); jz('pipe_put')
    get(OUT); emit(0xb8); jnz('hook_group')
    get(0xcb78); put(BYTE); bc(0x0301); hl(BYTE); call('sys_write')
    jc('stream_io_error'); cp(1); jnz('stream_io_error'); get(BYTE); ret()
    label('stream_io_error'); ld(1); jp('proc_exit')
    label('pipe_put'); get(0xcb78); emit(0xf5)
    label('pipe_retry'); get(RD); emit(0xb7); jz('pipe_broken')
    get(ring_count); cp(CAP); jc('pipe_room')
    ld(WRITE_WAIT); call('stream_sleep'); jp('pipe_retry')
    label('pipe_room'); emit(0x47); get(HEAD); emit(0x80,0xe6,CAP-1,0x5f,0x16,0)
    hl(PIPE_BUFFER); emit(0x19,0xf1,0x77,0xf5); hl(ring_count); emit(0x34)
    call('wake_reader'); emit(0xf1); ret()
    label('pipe_broken'); emit(0xf1); ld(141); jp('proc_exit')
    label('stream_sleep'); emit(0xf3,0xf5); get(CURRENT_PID); emit(0x3d); T.at(emit,T.STATE)
    emit(0xf1,0x77); jp('yield_save')

    # Reuse the normal merged directory walker. In iterator mode it
    # returns one visible record to userspace, never yielding inside VFS.
    label('sd_dirnext')
    hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('dir_parent')
    emit(0x2a,0x4f,0x7e,0xb7); jnz('sd_fail')
    emit(0x78); cp(ROOT); jz('dir_valid'); cp(VIEW_TOTAL); jnc('sd_fail')
    label('dir_valid'); put(PARENT); call('type'); cp(2); jnz('dir_bad')
    emit(0x79); cp(VIEW_TOTAL); jnc('sd_fail'); put(IDX)
    ld(255); put(directory_count); call('lsloop'); jc('sd_fail')
    call('dir_copy'); emit(0xd5); get(IDX); call('type'); emit(0xd1); cp(2); jnz('dir_done')
    # copyz advances DE beyond the terminator.
    ld(47); emit(0x1b,0x12,0x13); zero(); emit(0x12)
    label('dir_done'); get(IDX); emit(0xb7); jp('sd_result')
    label('dir_bad'); de(0xfffe); ret()
    label('dir_parent'); cp(255); jnz('sd_fail'); emit(0x78); cp(255); jnz('sd_fail')
    emit(0x2a,0x47,0x7e,0xb7); jnz('sd_fail')
    emit(0x78); cp(ROOT); jnz('dir_ancestor'); get(CWD)
    label('dir_ancestor'); cp(VIEW_TOTAL); jnc('sd_fail'); put(IDX)
    call('record'); call('dir_copy'); get(IDX); call('parentof'); emit(0xb7); jp('sd_result')
    label('dir_copy'); emit(0xe5); hl(10); emit(0x39,0x2a,0x5f,0x56,0xe1); jp('copyz')

    # A program that can batch writes may use the inherited raw output
    # handle directly. Pipe/terminal destinations still use ordinary putc.
    label('sd_output_fd'); get(OUT); emit(0xb7); jz('sd_fail')
    emit(0x47); get(CURRENT_PID); emit(0xb8); jnz('sd_fail')
    de(3); ret()
