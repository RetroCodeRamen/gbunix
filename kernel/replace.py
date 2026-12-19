"""Bounded whole-file redo for ordinary writable GBUFS records.

BE05 is shared with legacy A5 publication. A6 commits the full replacement
body in BE06..BEF8. Every byte required to redo comes from that body or an
unchanged tail. The former head can therefore be reused even at ENOSPC.
"""
MARKER = 0xbe05
DEST, PARENT_ID, HEAD, RELEASE, LENGTH = range(0xbe06, 0xbe0b)
FILENAME = 0xbe0b
PAYLOAD = FILENAME + 12
LIMIT = 224
SUM = PAYLOAD + LIMIT
assert SUM + 2 <= 0xbf00
# Non-reentrant chain scratch, reused only within the call.
SIZE = 0xcb32
OLD_HEAD = 0xcb36
OLD_NEXT = 0xcb40
MODE_BYTE = 0xcb45

def build_replace(g):
    """Bank 1 owns name resolution, whole-chain validation and reclamation."""
    globals().update(g)
    label('sd_replace')
    get(JFAULT); emit(0xb7); jnz('sd_fail')
    get(MARKER); emit(0xb7); jnz('sd_fail')
    emit(0xf8,2,0x2a,0x66,0x6f)  # HL = path
    call('resolve'); jc('replace_missing')
    cp(N); jnc('replace_factory')
    put(DID); call('type'); cp(1); jnz('sd_fail')
    # Validates inline or every block. Leaves the last block in CACHE.
    get(DID); call('pub_validate'); jc('sd_fail')
    get(OLD_HEAD); emit(0xb7); jz('replace_no_next')
    call('chain_next')
    label('replace_no_next'); put(OLD_NEXT)
    ld(1); jp('replace_run')
    label('replace_missing')
    get(TMP); cp(1); jnz('sd_fail')
    call('writable_parent'); jc('sd_fail')
    call('freefile'); jc('sd_fail')
    put(DID); zero(); put(OLD_HEAD); put(OLD_NEXT)
    ld(2); jp('replace_run')
    label('replace_replay'); zero()
    label('replace_run')
    call('txn_apply'); emit(0xd8)  # carry on refusal or malformed replay
    get(RELEASE); call('chain_free')
    zero(); put(MARKER); de(0); ret()

def build_replace_fixed(g):
    """Fixed leaf. SLOT has been range checked, SRAM selected back to zero."""
    globals().update(g)
    label('txn_saveblock');call('initblocklink');jp('saveblock')
    label('initblocklink')
    get(SLOT); call('blockaddr'); de(509); emit(0x19)
    zero(); emit(0x22,0x2f,0x77)
    zero(); put(0x4000); ret()

def build_replace_service(g):
    """Bank 15. No scheduling, ROM remapping, callback or nested thunk."""
    globals().update(g)
    def copy_n():
        call('txn_copy')
    def valid_block(addr):
        get(addr); hl(CAPEND); emit(0xbe); jnc('txn_fault')
    def fail(result):
        de(result & 0xffff); emit(0x37); ret()

    label('service_txn_apply')
    emit(0xb7); jz('txn_redo')
    put(MODE_BYTE)
    # Extra bank-1 and thunk return addresses put path at SP+6.
    # No writes until all capacity, argument and compare checks succeed.
    emit(0xf8,10,0x2a,0x47,0x7e,0xb7); jnz('txn_bad')
    emit(0x78); cp(LIMIT+1); jnc('txn_bad')
    emit(0xb7); jz('txn_expect')
    emit(0xf8,8,0x2a,0xb6); jz('txn_bad')
    label('txn_expect')
    emit(0xf8,14,0x2a,0x47,0x7e,0xb7); jz('txn_exact')
    cp(255); jnz('txn_bad')
    emit(0x78); cp(254); jz('txn_capacity')
    cp(255); jnz('txn_bad')
    get(MODE_BYTE); cp(2); jnz('txn_conflict'); jp('txn_capacity')
    label('txn_exact')
    emit(0x78); cp(LIMIT+1); jnc('txn_bad')
    get(MODE_BYTE); cp(1); jnz('txn_conflict')
    get(SIZE+1); emit(0xb7); jnz('txn_conflict')
    get(SIZE); emit(0xb8); jnz('txn_conflict')
    emit(0xb7); jz('txn_capacity')
    emit(0xf8,12,0x2a,0x66,0x6f,0x7c,0xb5); jz('txn_bad')
    de(CACHE)
    label('txn_cmp'); emit(0x1a,0xbe); jnz('txn_conflict')
    emit(0x13,0x23,0x05); jnz('txn_cmp')

    label('txn_capacity')
    hl(NAME); call('txn_name'); jc('txn_bad')
    emit(0xf8,10,0x7e); cp(48); jc('txn_inline_plan')
    get(OLD_HEAD); emit(0xb7); jz('txn_find')
    emit(0x47); get(OLD_NEXT); emit(0x4f); jp('txn_plan')
    label('txn_find')
    hl(MAP); emit(0x06,1)
    label('txn_scan')
    get(CAPEND); emit(0xb8); jz('txn_full')
    emit(0x2a,0xb7); jz('txn_found')
    emit(0x04); jp('txn_scan')
    label('txn_found'); emit(0x0e,0); jp('txn_plan')
    label('txn_inline_plan'); get(OLD_HEAD); emit(0x4f,0x06,0)
    # B is the new head. C is the first obsolete block (possibly zero).
    label('txn_plan')
    get(DID); put(DEST); get(PARENT); put(PARENT_ID)
    emit(0x78); put(HEAD); emit(0x79); put(RELEASE)
    # Zero-pad the name so stale path scratch never reaches the journal.
    hl(NAME); de(FILENAME); emit(0x06,12)
    label('txn_putname')
    emit(0x7e,0x12,0x13,0xb7); jz('txn_pad')
    emit(0x23)
    label('txn_pad'); emit(0x05); jnz('txn_putname')
    emit(0xf8,10,0x7e); put(LENGTH); emit(0x47)
    emit(0xf8,8,0x2a,0x66,0x6f); de(PAYLOAD); copy_n()
    call('txn_check'); emit(0x7a); put(SUM); emit(0x7b); put(SUM+1)
    ld(0xa6); put(MARKER)

    # Re-entry from boot or immediately after commit. No dependency on
    # the possibly torn target, its old head contents, or allocation bits.
    label('txn_redo')
    get(LENGTH); cp(LIMIT+1); jnc('txn_fault')
    call('txn_check')
    get(SUM); emit(0xba); jnz('txn_fault')
    get(SUM+1); emit(0xbb); jnz('txn_fault')
    get(DEST); cp(N); jnc('txn_fault')
    get(PARENT_ID); cp(ROOT); jz('txn_parent_ok')
    cp(N); jc('txn_parent_ram')
    for parent in (BIN,BOOT,LIB,ETC,USR,USRBIN,DEV,PROC):
        cp(parent); jz('txn_parent_ok')
    jp('txn_fault')
    label('txn_parent_ram')
    emit(0x47); get(DEST); emit(0xb8); jz('txn_fault')
    emit(0x78); call('txn_record'); emit(0x7e,0xb7); jz('txn_fault')
    de(63); emit(0x19,0x7e); cp(2); jnz('txn_fault')
    label('txn_parent_ok')
    hl(FILENAME); call('txn_name'); jc('txn_fault')
    valid_block(RELEASE); valid_block(HEAD)
    emit(0xb7); jz('txn_check_small')
    emit(0x47); get(RELEASE); emit(0xb8); jz('txn_fault')
    get(LENGTH); cp(48); jc('txn_fault'); jp('txn_data')
    label('txn_check_small')
    get(LENGTH); cp(48); jnc('txn_fault')
    label('txn_data')
    get(LENGTH); put(DLEN); emit(0x47)
    zero(); put(DLENHI)
    hl(PAYLOAD); de(CACHE); copy_n()
    get(HEAD); put(SLOT); emit(0xb7); jz('txn_directory')
    emit(0x3d,0x5f,0x16,0); hl(MAP); emit(0x19,0x36,1)
    call('txn_saveblock')
    label('txn_directory')
    get(DEST); call('txn_record'); emit(0x54,0x5d)
    hl(FILENAME); emit(0x06,12); copy_n()
    get(HEAD); emit(0x12,0x13,0xb7); jnz('txn_parent')
    get(LENGTH); emit(0x12,0x13,0x47)
    emit(0xd5,0xc5); call('checkcache'); emit(0xc1,0xd1,0x12,0x13)
    hl(CACHE); copy_n()
    label('txn_parent')
    get(DEST); call('txn_record'); de(62); emit(0x19)
    get(PARENT_ID); emit(0x22,0x36,1)
    zero(); ret()

    label('txn_record')
    # Only writable IDs, no branch through ROMFS.
    de(REC); emit(0x6f,0x26,0,0x29,0x29,0x29,0x29,0x29,0x29,0x19); ret()
    label('txn_copy'); emit(0x78,0xb7,0xc8)
    label('txn_copy_next'); emit(0x2a,0x12,0x13,0x05); jnz('txn_copy_next'); ret()
    # Two running sums mod 256 over header and exactly LENGTH payload bytes.
    label('txn_check'); get(LENGTH); emit(0xc6,PAYLOAD-DEST,0x47); hl(DEST); de(0)
    label('txn_sum'); emit(0x2a,0x82,0x57,0x83,0x5f,0x05); jnz('txn_sum'); ret()
    label('txn_name')
    emit(0x7e,0xb7); jz('txn_invalid')
    emit(0x06,12)
    label('txn_char')
    emit(0x2a,0xb7,0xc8); cp(33); jc('txn_invalid')
    cp(127); jnc('txn_invalid'); cp(47); jz('txn_invalid')
    emit(0x05); jnz('txn_char')
    label('txn_invalid'); emit(0x37); ret()
    label('txn_fault'); ld(1); put(JFAULT); put(SAFE)
    label('txn_bad'); fail(-1)
    label('txn_full'); fail(-2)
    label('txn_conflict'); fail(-3)
