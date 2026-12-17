"""Reproduce the 0.6.5.4/0.6.5.5 shell audit from repository root; requires both release tags and ROMs."""
from pathlib import Path
import tempfile,shutil,subprocess,statistics,json,sys
from pyboy import PyBoy
from tools.save_tool import import_file
from tests.test import CPU
P=Path.cwd()
s=import_file(CPU().boot().sram,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
out={}
extra=[(sys.argv[1],True,"optimized")] if len(sys.argv)>1 else []
for v,native,label in [('0.6.5.4',False,'old_rom'),('0.6.5.5',False,'new_recovery'),('0.6.5.5',True,'gsh')]+extra:
 raw=(P/'dist/symbols.txt').read_text() if '--worktree' in sys.argv and v==sys.argv[1] else subprocess.check_output(['git','show',f'v{v}:dist/symbols.txt'],text=True)
 sy={n:int(a,16) for a,n in (l.split() for l in raw.splitlines())}
 with tempfile.TemporaryDirectory() as td:
  f=Path(td)/'bench.gbc';shutil.copyfile(P/'dist'/f'gbunix-{v}.gbc',f);Path(str(f)+'.ram').write_bytes(s)
  g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
  g.set_emulation_speed(0)
  st={'frame':0,'ready':0,'armed':False,'start':None,'end':None,'renders':0,'colors':0,'gbclear':0}
  def tick():
   st['frame']+=1;g.tick(1,False)
  def ready(_):
   st['ready']+=1
   if st['armed'] and st['start'] is not None and st['end'] is None:st['end']=st['frame']
  def start(_):
   if st['armed'] and st['start'] is None:st['start']=st['frame']
  def render(_):
   if st['armed'] and st['start'] is not None and st['end'] is None:st['renders']+=1
  def color(_):
   if st['armed'] and st['start'] is not None and st['end'] is None:st['colors']+=1
  def clear(_):
   if st['armed'] and st['start'] is not None and st['end'] is None:st['gbclear']+=1
  def hook(n,fn):a=sy[n];g.hook_register(a//16384,a,fn,None)
  def seed(cmd):
   b=cmd.encode()
   g.memory[0xc000]=len(b);g.memory[0xc020:0xc020+len(b)+1]=b+b'\0'
  def wait(pred):
   for _ in range(600):
    if pred():return
    tick()
   raise RuntimeError((label,st,bytes(g.memory[0xc100:0xc100+360])))
  hook('main',ready);hook('key_start',start);hook('render',render);hook('color_render',color);hook('term_clear',clear)
  try:
   if 'init_start' in sy:g.button_press('b')
   wait(lambda:st['ready']>0)
   if 'init_start' in sy:g.button_release('b')
   for _ in range(10):tick()
   if native:
    hook('stdin_poll',ready);hook('stdin_submit',start)
    before=st['ready'];seed('gsh');g.button_press('start');tick();g.button_release('start')
    wait(lambda:g.memory[0xc680]==1 and g.memory[0xcb69]==1 and st['ready']>before)
    for _ in range(10):tick()
   res={}
   for cmd in ['pwd','echo hello world','ls /home','cat sample.txt','sdhello','sdargs alpha beta','missing','clear','ls /usr/bin']:
    vals=[]
    for rep in range(3):
     for _ in range(6+rep):tick()
     seed(cmd);st.update(armed=True,start=None,end=None,renders=0,colors=0,gbclear=0)
     g.button_press('start')
     wait(lambda:st['start'] is not None)
     g.button_release('start')
     wait(lambda:st['end'] is not None)
     vals.append([st['end']-st['start']+1,st['renders'],st['colors'],st['gbclear']])
     st['armed']=False
    res[cmd]=vals
    print(label,cmd,vals,flush=True)
   if native:
    for _ in range(10):tick()
    before=st['ready'];seed('gbtop');g.button_press('start');tick();g.button_release('start')
    wait(lambda:st['ready']>before)
    for _ in range(20):tick()
    print('GSH GBTOP SCREEN',repr(bytes(g.memory[0xc100:0xc100+360])),flush=True)
   out[label]=res
  finally:g.stop(save=False)
Path('/tmp/gbunix-shell-frames.json').write_text(json.dumps(out,indent=2))
