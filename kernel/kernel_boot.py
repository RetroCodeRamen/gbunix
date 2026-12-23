"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
def build_kernel_boot(g):
 globals().update(g)
 # Boot: disable interrupts, wait for VBlank before switching LCD off.
 label('boot'); emit(0xf3); op16(0x31,0xd000); jp('stack_paint'); label('boot_stack_ready'); ldhget(0x40); emit(0xe6,0x80); jz('lcd_off'); label('boot_wait'); ldhget(0x44); cp(144); jc('boot_wait'); zero(); ldhput(0x40)
 label('lcd_off'); zero(); ldhput(0x0f); ldhput(0xff); ldhput(0x42); ldhput(0x43); ldhput(0x4f); ldhput(0x70); ld(0xe4); ldhput(0x47)
 # Color palette: warm cream, mint, forest, near black. DMG ignores CGB registers.
 ld(0x80); ldhput(0x68)
 call("color_init")
 # With LCD off, hide all 40 objects before a foreground app can enable OBJ.
 hl(0xfe00); emit(0x06,160); zero(); label('obj_clear'); emit(0x22,0x05); jnz('obj_clear')
 # OBJ palette 0: transparent, outline, paper, accent.
 ld(0x80); ldhput(0x6a)
 for color in (0,0x0c83,0x7fff,0x1aff):
  ld(color & 255); ldhput(0x6b); ld(color >> 8); ldhput(0x6b)
 # Clear VRAM maps and load 4096-byte tile font.
 ld(FACTORY_MANIFEST['font_offset']//16384); put(0x2000); zero(); put(0x3000); hl(0x8000); de(0x4000); bc(1024); label('fontloop'); emit(0x1a,0x13,0x22,0x22,0x0b,0x78,0xb1); jnz('fontloop')
 de(0x4000); bc(1024); label('fontinverse'); emit(0x1a,0x13,0x2f,0x22,0x22,0x0b,0x78,0xb1); jnz('fontinverse')
 ld(1); put(0x2000); hl(0x9800); bc(2048); label('mapclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('mapclear')
 # CGB attribute map must start with palette 0 and no tile attributes.
 ld(1); ldhput(0x4f); hl(0x9800); bc(2048); label('attrclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('attrclear'); zero(); ldhput(0x4f)
 hl(0xc000); bc(0x300); label('wclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('wclear')
 # Enable cartridge SRAM; initialize only on missing signature.
 ld(0x0a); put(0x0000); ld(1); put(0x2000); zero(); put(0x3000); put(0x4000)
 call('sram_detect'); jc('oldsave'); get(0xa000); cp(0x47); jnz('initfs'); get(0xa001); cp(0x42); jnz('initfs'); get(0xa002); cp(0x55); jnz('initfs'); get(0xa003); cp(10); jnz('oldsave'); call('capacity_marker'); emit(0x47); get(0xa006); emit(0xb8); jnz('oldsave'); jp('fsready')
 label('initfs'); hl(0xa000); bc(8192); label('fsclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('fsclear'); copy('homestr',REC+4*STRIDE); ld(ROOT); put(REC+4*STRIDE+62); ld(2); put(REC+4*STRIDE+63)
 for i,v in enumerate([0x42,0x55,10],1): ld(v); put(0xa000+i)
 # Commit signature last: interruption before this point repeats initialization.
 call('capacity_marker'); put(0xa006); ld(0x47); put(0xa000)
 label('fsready'); call('boot_begin'); call('history_boot'); call('publish_replay'); zero(); call('swap_sweep'); call('app_boot'); call('factory_init'); call('boot_guard'); call('splash'); ld(4); put(CWD); hl(SCREEN); bc(360); label('screenclear'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('screenclear')
 copy('banner',SCREEN); copy('rule',SCREEN+20); copy('controls1',SCREEN+320); copy('controls2',SCREEN+340); call('clearout'); printstr('welcome'); get(SAFE); emit(0xb7); jz('bootnormalmsg'); printstr('safebanner'); label('bootnormalmsg'); call('drawui'); call('render'); ld(0x91); ldhput(0x40)
 call('boot_success'); call('init_start')
 # Incompatible signed saves are never silently reformatted.
 jp('main'); label('oldsave'); hl(SCREEN); bc(360); label('oldscreen'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('oldscreen'); copy('banner',SCREEN); copy('oldsave1',SCREEN+40); copy('oldsave2',SCREEN+60); copy('oldsave3',SCREEN+80); call('render'); ld(0x91); ldhput(0x40); label('oldsavehalt'); jp('oldsavehalt')
 # TanuX splash after safe initialization, before any launch (kernel/splash.py).
 from kernel.splash import build_splash; build_splash(g)
