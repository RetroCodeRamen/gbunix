"""Experimental GBC IR transport, normal CPU speed only.
Pulse-pair encoding, CRC-8, bounded waits, no auto-overwrite. Physical testing required.
"""
def build_ir_transfer(g):
 globals().update(g)
 IRBYTE=0xcb11; IRBITS=0xcb12; IRCRC=0xcb13; IRINDEX=0xcb14; IRLEN=0xcb15; IRRESULT=0xcb16; IRTEMP=0xcb17; IRBIT=0xcb18
 # CRC8 polynomial 0x07, initial 0. Input A=byte. Preserves no registers.
 label('ir_crc'); emit(0x47); get(IRCRC); emit(0xa8,0x06,8); label('ir_crc_bit'); emit(0x87); jnc('ir_crc_next'); emit(0xee,7); label('ir_crc_next'); emit(0x05); jnz('ir_crc_bit'); put(IRCRC); ret()
 # bounded LED pulse is implemented in extensions. Transmit MSB first,
 # 40 or 100 iterations of 20 T-cycles dark gap; ~1 ms between pairs.
 label('ir_txbyte'); put(IRBYTE); ld(8); put(IRBITS); label('ir_txbit'); get(IRBYTE); emit(0x87); put(IRBYTE); jnc('ir_txzero'); ld(100); jp('ir_txgap'); label('ir_txzero'); ld(40); label('ir_txgap'); put(IRBIT); ld(1); call('ir_led'); get(IRBIT); emit(0x47); label('ir_gaploop'); emit(0x05); jnz('ir_gaploop'); ld(1); call('ir_led'); emit(0x06,200); label('ir_interloop'); emit(0x05); jnz('ir_interloop'); get(IRBITS); emit(0x3d); put(IRBITS); jnz('ir_txbit'); ret()
 # Poll for rising light (RP bit1 low). DE is outer timeout chunks, BC inner.
 # B-cancel checked between chunks (joy() clobbers B/C). Use 0xffff count
 # per chunk (~0.8s at normal speed); subsequent symbols have shorter waits.
 label('ir_wait_light'); bc(0xffff); label('ir_wait_poll'); ldhget(0x56); emit(0xe6,2); jz('ir_wait_ok'); emit(0x0b,0x78,0xb1); jnz('ir_wait_poll'); emit(0x1b,0x7a,0xb3); jz('ir_rx_fail'); emit(0xd5); call('joy'); emit(0xe6,0x20,0xd1); jnz('ir_rx_fail'); jp('ir_wait_light'); label('ir_wait_ok'); zero(); ret()
 # Wait for pulse to end (bounded). Count dark duration to second pulse.
 label('ir_rxbit'); de(1); call('ir_wait_light'); jc('ir_rx_fail'); emit(0x06,0); label('ir_wait_dark'); ldhget(0x56); emit(0xe6,2); jnz('ir_countgap'); emit(0x04); jnz('ir_wait_dark'); jp('ir_rx_fail')
 label('ir_countgap'); emit(0x06,0); label('ir_countloop'); ldhget(0x56); emit(0xe6,2); jz('ir_gotgap'); emit(0x04,0x78); cp(100); jc('ir_countloop'); jp('ir_rx_fail')
 label('ir_gotgap'); emit(0x78); cp(5); jc('ir_rx_fail'); cp(25); jc('ir_rxzero'); ld(1); jp('ir_savebit'); label('ir_rxzero'); zero(); label('ir_savebit'); put(IRBIT)
 # Consume second pulse before returning; next pair follows a long gap.
 emit(0x06,0); label('ir_endpulse'); ldhget(0x56); emit(0xe6,2); jnz('ir_bitdone'); emit(0x04); jnz('ir_endpulse'); jp('ir_rx_fail'); label('ir_bitdone'); get(IRBIT); emit(0xb7); ret()
 # First bit waits for initial sender (up to 24 chunks); later bits use short timeout.
 # Reuse the first already-detected pulse by entering at the dark loop.
 label('ir_rxfirst'); de(24); call('ir_wait_light'); jc('ir_rx_fail'); zero(); put(IRBYTE); ld(8); put(IRBITS); emit(0x06,0); call('ir_wait_dark'); jc('ir_rx_fail'); jp('ir_rxaccum')
 label('ir_rxbyte'); zero(); put(IRBYTE); ld(8); put(IRBITS); label('ir_rxnext'); call('ir_rxbit'); jc('ir_rx_fail'); label('ir_rxaccum'); emit(0x47); get(IRBYTE); emit(0x87,0xb0); put(IRBYTE); get(IRBITS); emit(0x3d); put(IRBITS); jnz('ir_rxnext'); get(IRBYTE); emit(0xb7); ret()
 label('ir_rx_fail'); emit(0x37); ret()
 # Send any existing regular file from its VFS bytes. Factory ROM and covers can be copied.
 label('ir_send'); call('getarg'); emit(0x7e,0xb7); jz('ir_badpath'); call('resolve'); jc('ir_badpath'); put(TARGET); call('type'); cp(1); jnz('ir_badpath'); get(TARGET); call('path_data'); jc('ir_badpath'); call('single_only'); jc('largeunsupported'); get(DID); call('path_data'); de(IOBUF); get(DLEN); put(IRLEN); emit(0x47,0xb7); jz('ir_sendready'); label('ir_sendcopy'); emit(0x2a,0x12,0x13,0x05); jnz('ir_sendcopy'); label('ir_sendready'); printstr('ir_sending'); call('viewrender'); call('render'); zero(); put(IRCRC); put(IRINDEX); ld(0xa7); call('ir_txbyte'); get(IRLEN); call('ir_crc'); get(IRLEN); call('ir_txbyte'); label('ir_sendloop'); get(IRINDEX); emit(0x47); get(IRLEN); emit(0xb8); jz('ir_sendcheck'); get(IRINDEX); emit(0x5f,0x16,0); hl(IOBUF); emit(0x19,0x7e); put(IRTEMP); call('ir_crc'); get(IRTEMP); call('ir_txbyte'); get(IRINDEX); emit(0x3c); put(IRINDEX); jp('ir_sendloop'); label('ir_sendcheck'); get(IRCRC); call('ir_txbyte'); zero(); ldhput(0x56); call('clearout'); printstr('ir_senddone'); ret()
 # Receive into WRAM, validate full frame, then create new file (never overwrite).
 label('ir_recv'); get(JFAULT); emit(0xb7); jnz('historyblocked'); get(0xbe05); emit(0xb7); jnz('historyblocked'); call('getarg'); emit(0x7e,0xb7); jz('ir_badpath'); call('resolve'); jnc('ir_exists'); get(TMP); cp(1); jnz('ir_badpath'); call('writable_parent'); jc('ir_badpath'); call('freefile'); jc('ir_nospace'); printstr('ir_waiting'); call('viewrender'); call('render'); ld(0xc0); ldhput(0x56); bc(14000); label('ir_rxwarm'); emit(0x0b,0x78,0xb1); jnz('ir_rxwarm'); zero(); put(IRCRC); put(IRINDEX); call('ir_rxfirst'); jc('ir_receiveerror'); cp(0xa7); jnz('ir_receiveerror'); call('ir_rxbyte'); jc('ir_receiveerror'); put(IRLEN); call('ir_crc'); label('ir_recvloop'); get(IRINDEX); emit(0x47); get(IRLEN); emit(0xb8); jz('ir_recvcheck'); call('ir_rxbyte'); jc('ir_receiveerror'); put(IRTEMP); call('ir_crc'); get(IRINDEX); emit(0x5f,0x16,0); hl(CACHE); emit(0x19); get(IRTEMP); emit(0x77); get(IRINDEX); emit(0x3c); put(IRINDEX); jp('ir_recvloop'); label('ir_recvcheck'); call('ir_rxbyte'); jc('ir_receiveerror'); emit(0x47); get(IRCRC); emit(0xb8); jnz('ir_receiveerror'); zero(); ldhput(0x56); get(IRLEN); cp(48); jc('ir_create'); call('findfree'); jc('ir_nospace'); put(IRINDEX); label('ir_create'); ld(1); put(OP); call('create'); jc('ir_nospace'); get(TARGET); put(DID); get(IRLEN); put(DLEN); zero(); put(DLENHI); get(IRLEN); emit(0xb7); jz('ir_received'); cp(48); jc('ir_inline'); get(IRINDEX); put(SLOT); zero(); put(0xbe08); call('blockredo_stage_cached'); jp('ir_received'); label('ir_inline'); call('inline_commit'); jc('ir_nospace'); label('ir_received'); call('clearout'); printstr('ir_recvdone'); ret()
 label('ir_receiveerror'); zero(); ldhput(0x56); call('clearout'); printstr('ir_err'); ret()
 for n,t in [('ir_badpath','Invalid IR path.'),('ir_exists','File already exists.'),('ir_nospace','No space for file.')]:
  label(n); printstr(n+'_msg'); ret(); string(n+'_msg',t)
 for n,t in {'ir_sending':'IR sending...','ir_waiting':'IR waiting...\nAim ports. B cancel.','ir_senddone':'IR frame sent.\nNo ACK in alpha.','ir_recvdone':'IR file received.','ir_err':'IR failed/timeout.\nNo file created.'}.items(): string(n,t)
