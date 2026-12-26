#!/usr/bin/env python3
"""Experimental C subset compiler: pycparser AST -> real SM83 GBX/4 machine code."""
import argparse, ast, re, subprocess, sys
from pathlib import Path
from pycparser import c_ast as C, c_parser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from c_sdk.app_sdk import App
try: from .format_lower import lower
except ImportError: from format_lower import lower
ROOT=Path(__file__).resolve().parent
# Array length: a number or a sum of numbers, such as GB_TEXT_LINE_MAX+1.
def dim(n):
 if isinstance(n,C.BinaryOp) and n.op=='+':return dim(n.left)+dim(n.right)
 if isinstance(n,C.Constant):return int(n.value,0)
 raise ValueError('unsupported array length')
# Type representation: scalar 'int' or 'char', ('ptr', type), ('array', type, length).
def typ(n):
 if isinstance(n,C.TypeDecl): return typ(n.type)
 if isinstance(n,C.IdentifierType):
  if set(n.names)<= {'unsigned','signed','int','short','char','void'}: return 'char' if 'char' in n.names else 'int'
  raise ValueError('unsupported type '+str(n.names))
 if isinstance(n,C.PtrDecl):return ('ptr',typ(n.type))
 if isinstance(n,C.ArrayDecl):return ('array',typ(n.type),dim(n.dim) if n.dim else 0)
 raise ValueError('unsupported declaration '+type(n).__name__)
def size(t):return 1 if t=='char' else size(t[1])*t[2] if isinstance(t,tuple) and t[0]=='array' else 2
def ptr(t):return isinstance(t,tuple) and t[0] in ('ptr','array')
def decay(t):return ('ptr',t[1]) if isinstance(t,tuple) and t[0]=='array' else t
def shorten_branches(app):
 """Relax symbolic JP instructions in a single compiler output bank.

 Relocate every address including calls, data, and long jumps. The final
 displacement can only decrease in magnitude as intervening bytes vanish.
 Numeric syscall addresses and raw bytes have no relocations.
 """
 from bisect import bisect_left
 from c_sdk.app_sdk import BASE
 jr={0xc3:0x18,0xc2:0x20,0xca:0x28,0xd2:0x30,0xda:0x38}
 dropped=[]
 for pos,name in app.fix:
  # pos points to the first operand byte. A forward target also shifts
  # left by one when this branch shrinks.
  dest=app.labels[name]-BASE
  if app.code[pos-1] in jr and -128<=dest-pos-1-(dest>pos)<=127:
   dropped.append(pos+1)
 def move(offset):
  return offset-bisect_left(dropped,offset)
 for name,dest in app.labels.items():
  app.labels[name]=BASE+move(dest-BASE)
 short=set(dropped)
 remaining=[]
 for pos,name in app.fix:
  if pos+1 in short:
   delta=app.labels[name]-BASE-move(pos)-1
   assert -128<=delta<=127
   app.code[pos-1]=jr[app.code[pos-1]]
   app.code[pos]=delta&255
  else:
   remaining.append((move(pos),name))
 app.fix=remaining
 app.code=bytearray(v for i,v in enumerate(app.code) if i not in short)

class Compiler:
 def __init__(self,tree):
  self.a=App();self.data={};self.globals={};self.env={};self.functions={};self.done=set();self.pending=[];self.n=0;self.loop=[];self.current='';self.graph={};self.init=[]
  for node in tree.ext:
   if isinstance(node,C.FuncDef):
    f=node.decl.name; params=[]
    for p in node.decl.type.args.params if node.decl.type.args else []:
     if isinstance(p,C.Typename):continue
     t=typ(p.type);t=decay(t);params.append((p.name,t,self.reserve('param_'+f+'_'+p.name,t)))
    if f in self.functions:raise ValueError('duplicate function '+f)
    self.functions[f]=(node,params)
   elif isinstance(node,C.Decl) and not isinstance(node.type,C.FuncDecl):
    t=typ(node.type); lab=self.reserve('global_'+node.name,t);self.globals[node.name]=(lab,t)
    if node.init:self.init.append((node.name,node.init))
  self.builtins={'kopen':(2,self.kopen),'kread':(3,self.kread),'kwrite':(3,self.kwrite),'kclose':(1,self.kclose),'kputc':(1,self.kputc),'kputs':(1,self.kputs),'kalloc':(1,self.kalloc),'kexit':(1,self.kexit),'kseek':(2,self.kseek),'ktruncate':(1,self.ktruncate),'kgetchar':(0,self.kgetchar),'kend':(1,self.kend),'kfar':(1,self.kfar)}
 def reserve(self,n,t):
  lab='v_'+n+'_'+str(len(self.data));nbytes=size(t)
  if not 0<nbytes<=4096:raise ValueError('invalid object size')
  self.data[lab]=bytes(nbytes);return lab
 def e(self,*v):self.a.emit(*v)
 def op(self,o,v):self.a.address(o,v)
 def label(self,n):self.a.label(n)
 def unique(self):self.n+=1;return 'L'+str(self.n)
 def lookup(self,n):
  if n in self.env:return self.env[n]
  if n in self.globals:return self.globals[n]
  raise ValueError('unknown variable '+n)
 def load(self,t):
  if isinstance(t,tuple) and t[0]=='array':return
  if size(t)==1:self.e(0x6e,0x26,0)
  else:self.e(0x2a,0x66,0x6f)
 def store(self,t): # DE address, HL value; preserve result
  self.e(0x7d,0x12)
  if size(t)==2:self.e(0x13,0x7c,0x12)
  else:self.e(0x26,0)
 def save(self,lab,t):self.op(0x11,lab);self.store(t)
 def get(self,lab,t='int'):self.op(0x21,lab);self.load(t)
 def etype(self,n):
  if isinstance(n,C.ID):return self.lookup(n.name)[1]
  if isinstance(n,C.ArrayRef):return self.etype(n.name)[1]
  if isinstance(n,C.Constant):return ('ptr','char') if n.type=='string' else 'int'
  if isinstance(n,C.UnaryOp):
   if n.op=='*':return self.etype(n.expr)[1]
   if n.op=='&':return ('ptr',self.etype(n.expr))
   if n.op in ('p++','p--','++','--'):return self.etype(n.expr)
  if isinstance(n,C.BinaryOp) and n.op in ('+','-'):
   t=self.etype(n.left);return decay(t) if ptr(t) else 'int'
  if isinstance(n,C.FuncCall) and n.name.name in self.functions:return typ(self.functions[n.name.name][0].decl.type.type)
  if isinstance(n,C.Assignment):return self.etype(n.lvalue)
  return 'int'
 def addr(self,n):
  if isinstance(n,C.ID):lab,t=self.lookup(n.name);self.op(0x21,lab);return t
  if isinstance(n,C.UnaryOp) and n.op=='*':self.expr(n.expr);return self.etype(n.expr)[1]
  if isinstance(n,C.ArrayRef):
   t=self.etype(n.name)[1];self.expr(n.name);self.e(0xe5);self.expr(n.subscript)
   if size(t)==2:self.e(0x29)
   elif size(t)!=1:raise ValueError('nested arrays not supported')
   self.e(0xd1,0x19);return t
  raise ValueError('unsupported lvalue '+type(n).__name__)
 def truth(self):self.e(0x7c,0xb5)
 def boolval(self,jump):
  end=self.unique();self.op(0x21,0);self.op({0xca:0xc2,0xc2:0xca,0xda:0xd2,0xd2:0xda}[jump],end);self.e(0x23);self.label(end)
 def number(self,n):
  if n.type=='char':return ord(ast.literal_eval(n.value))
  return int(re.sub(r'[uUlL]+$','',n.value),0)
 def expr(self,n):
  if isinstance(n,C.Constant):
   if n.type=='string':
    lab=self.unique();self.data[lab]=ast.literal_eval(n.value).encode('ascii')+b'\0';self.op(0x21,lab)
   else:self.op(0x21,self.number(n)&65535)
  elif isinstance(n,(C.ID,C.ArrayRef)) or isinstance(n,C.UnaryOp) and n.op=='*':self.load(self.addr(n))
  elif isinstance(n,C.Assignment):
   t=self.addr(n.lvalue);self.e(0xe5)
   if n.op=='=':self.expr(n.rvalue)
   else:
    self.load(t);self.e(0xe5);self.expr(n.rvalue);self.bin(n.op[:-1],t)
   self.e(0xd1);self.store(t)
  elif isinstance(n,C.UnaryOp):
   if n.op=='&':self.addr(n.expr)
   elif n.op=='sizeof':self.op(0x21,size(self.etype(n.expr)))
   elif n.op in ('p++','p--','++','--'):
    t=self.addr(n.expr);self.e(0xe5);self.load(t);post=n.op[0]=='p'
    if post:self.e(0x44,0x4d) # BC old
    for _ in range(size(t[1]) if ptr(t) else 1):self.e(0x23 if '+' in n.op else 0x2b)
    self.e(0xd1);self.store(t)
    if post:self.e(0x60,0x69)
   elif n.op in ('!','-','+','~'):
    self.expr(n.expr)
    if n.op=='!':self.truth();self.boolval(0xca)
    elif n.op=='-':self.e(0xaf,0x95,0x6f,0x3e,0,0x9c,0x67)
    elif n.op=='~':self.e(0x7d,0x2f,0x6f,0x7c,0x2f,0x67)
   else:raise ValueError('unary '+n.op)
  elif isinstance(n,C.BinaryOp):
   if n.op in ('&&','||'):
    short,end=self.unique(),self.unique();self.expr(n.left);self.truth();self.op(0xca if n.op=='&&' else 0xc2,short);self.expr(n.right);self.truth();self.boolval(0xc2);self.op(0xc3,end);self.label(short);self.op(0x21,int(n.op=='||'));self.label(end)
   else:self.expr(n.left);self.e(0xe5);self.expr(n.right);self.bin(n.op,self.etype(n.left))
  elif isinstance(n,C.FuncCall):
   if not isinstance(n.name,C.ID):raise ValueError('indirect call')
   self.call(n.name.name,list(n.args.exprs) if n.args else [])
  elif isinstance(n,C.Cast):self.expr(n.expr);self.e(0x26,0) if typ(n.to_type.type)=='char' else None
  else:raise ValueError('expression '+type(n).__name__)
 def bin(self,o,t): # left stack, right HL
  if o in ('+','-') and ptr(t) and size(t[1])==2:self.e(0x29)
  self.e(0xd1) # DE left, HL right
  if o=='+':self.e(0x19)
  elif o=='-':self.e(0x7b,0x95,0x6f,0x7a,0x9c,0x67)
  elif o in ('&','|','^'):
   op={'&':0xa5,'|':0xb5,'^':0xad}[o];self.e(0x7b,op,0x6f,0x7a,op-1,0x67)
  elif o in ('==','!=','<','>','<=','>='):
   if o in ('>','<='):self.e(0x7a,0x54,0x67,0x7b,0x5d,0x6f)
   # compare unsigned DE - HL, including full-width equality
   if o in ('==','!='):self.e(0x7b,0xad,0x47,0x7a,0xac,0xb0);self.boolval(0xca if o=='==' else 0xc2)
   else:self.e(0x7b,0x95,0x7a,0x9c);self.boolval(0xda if o in ('<','>') else 0xd2)
  else:raise ValueError('unsupported operator '+o)
 def call(self,name,args):
  if name in self.builtins:
   count,fn=self.builtins[name]
   if len(args)!=count:raise ValueError('arity '+name)
   for a in args:self.expr(a);self.e(0xe5)
   fn();return
  if name not in self.functions:raise ValueError('unresolved function '+name)
  self.graph.setdefault(self.current,set()).add(name)
  _,params=self.functions[name]
  if len(params)!=len(args):raise ValueError('arity '+name)
  for a in args:self.expr(a);self.e(0xe5)
  for _,t,lab in reversed(params):self.e(0xe1);self.save(lab,t)
  self.op(0xcd,'fn_'+name);self.pending.append(name)
 def status(self,adjust=0):
  fail,end=self.unique(),self.unique();self.op(0xda,fail)
  if adjust:self.e(0xc6,adjust)
  self.e(0x6f,0x26,0);self.op(0xc3,end);self.label(fail);self.op(0x21,65535);self.label(end)
 def kopen(self): # flags 0 read, 1 create; fd 3..6
  self.e(0xc1,0xe1,0x78,0xb1);create,end=self.unique(),self.unique();self.op(0xc2,create);self.op(0xcd,0x3000);self.op(0xc3,end);self.label(create);self.op(0xcd,0x301b);self.label(end);self.status(3)
 def kread(self):
  self.e(0xc1,0xe1,0xd1,0x78,0xb7);bad,end=self.unique(),self.unique();self.op(0xc2,bad);self.e(0x7b,0xd6,3,0x47);self.op(0xda,bad);self.op(0xcd,0x3003);self.status();self.op(0xc3,end);self.label(bad);self.op(0x21,65535);self.label(end)
 def kwrite(self):
  self.e(0xc1,0xe1,0xd1,0x78,0xb7);bad,term,end=self.unique(),self.unique(),self.unique();self.op(0xc2,bad);self.e(0x7b,0xfe,1);self.op(0xca,term);self.e(0xfe,2);self.op(0xca,term);self.e(0xd6,3,0x47);self.op(0xda,bad);self.op(0xcd,0x3006);self.status();self.op(0xc3,end)
  self.label(term);self.e(0xc5);loop,done=self.unique(),self.unique();self.label(loop);self.e(0x79,0xb7);self.op(0xca,done);self.e(0x2a,0xe5,0xc5);self.op(0xcd,0x3015);self.e(0xc1,0xe1,0x0d);self.op(0xc3,loop);self.label(done);self.e(0xe1);self.op(0xc3,end);self.label(bad);self.op(0x21,65535);self.label(end)
 def kend(self):self.e(0xe1,0x7d,0xd6,3,0x47);self.op(0xcd,0x300c);self.status()
 def kclose(self):self.e(0xe1,0x7d,0xd6,3,0x47);self.op(0xcd,0x3009);self.status()
 def ktruncate(self):self.e(0xe1,0x7d,0xd6,3,0x47);self.op(0xcd,0x300f);self.status()
 def kseek(self):self.e(0xe1,0xd1,0x7b,0xd6,3,0x47);self.op(0xcd,0x3030);self.status()
 def kfar(self):
  self.e(0xe1,0x7c,0xb7);bad,end=self.unique(),self.unique();self.op(0xc2,bad);self.e(0x45);self.op(0x21,0xd000);self.op(0xcd,0x3045);self.status();self.op(0xc3,end);self.label(bad);self.op(0x21,65535);self.label(end)
 def kgetchar(self):self.op(0xcd,0x3042);self.status()
 def kputc(self):self.e(0xe1,0xe5,0x7d);self.op(0xcd,0x3015);self.e(0xe1)
 def kputs(self):self.e(0xe1);self.op(0xcd,0x3018);self.op(0x21,0)
 def kalloc(self):self.e(0xc1);self.op(0xcd,0x3033)
 def kexit(self):
  if self.current!='main':raise ValueError('exit currently supported only directly inside main')
  self.e(0xe1,0xc9)
 def stmt(self,n):
  if n is None:return
  if isinstance(n,C.Compound):
   old=self.env.copy()
   for s in n.block_items or []:self.stmt(s)
   self.env=old
  elif isinstance(n,C.Decl):
   t=typ(n.type);lab=self.reserve(self.current+'_'+n.name,t);self.env[n.name]=(lab,t)
   if n.init:self.expr(n.init);self.save(lab,t)
  elif isinstance(n,C.DeclList):
   for d in n.decls:self.stmt(d)
  elif isinstance(n,C.Return):
   if n.expr:self.expr(n.expr)
   else:self.op(0x21,0)
   self.e(0xc9)
  elif isinstance(n,C.If):
   other,end=self.unique(),self.unique();self.expr(n.cond);self.truth();self.op(0xca,other);self.stmt(n.iftrue)
   if n.iffalse is not None:self.op(0xc3,end)
   self.label(other);self.stmt(n.iffalse);self.label(end)
  elif isinstance(n,(C.While,C.For)):
   top,cont,end=self.unique(),self.unique(),self.unique();self.loop.append((cont,end));old=self.env.copy()
   if isinstance(n,C.For):self.stmt(n.init)
   self.label(top)
   if n.cond:self.expr(n.cond);self.truth();self.op(0xca,end)
   self.stmt(n.stmt);self.label(cont)
   if isinstance(n,C.For):self.stmt(n.next)
   self.op(0xc3,top);self.label(end);self.loop.pop();self.env=old
  elif isinstance(n,C.Break):self.op(0xc3,self.loop[-1][1])
  elif isinstance(n,C.Continue):self.op(0xc3,self.loop[-1][0])
  elif isinstance(n,C.EmptyStatement):pass
  else:self.expr(n)
 def finish(self,name,overlay=False,relax=True):
  if 'main' not in self.functions:raise ValueError('missing main')
  # loader enters HL=raw args. argv0 is compiled executable name.
  self.current='entry';self.env={};raw=self.reserve('raw','int');self.save(raw,'int')
  for n,init in self.init:
   self.expr(init);self.save(*self.globals[n])
  start=self.functions['main'][1]
  if overlay and start:raise ValueError('overlay main must have no arguments')
  if len(start)==2:
   self.get(raw);self.e(0xe5);lab=self.unique();self.data[lab]=name.encode('ascii')+b'\0';self.op(0x21,lab);self.e(0xe5)
   for _,t,l in reversed(self.functions['crt_args'][1]):self.e(0xe1);self.save(l,t)
   self.op(0xcd,'fn_crt_args');self.pending.append('crt_args');self.save(start[0][2],start[0][1]);self.op(0x21,self.globals['crt_argv'][0]);self.save(start[1][2],start[1][1])
  elif len(start)!=0:raise ValueError('main requires zero or two params')
  self.op(0xcd,'fn_main');self.e(0x7d,0xc9);self.pending.append('main')
  while self.pending:
   f=self.pending.pop(0)
   if f in self.done:continue
   self.done.add(f);self.current=f;node,params=self.functions[f];self.env={n:(lab,t) for n,t,lab in params};self.label('fn_'+f);self.stmt(node.body);self.op(0x21,0);self.e(0xc9)
  def visit(f,path):
   if f in path:raise ValueError('recursive functions not supported')
   for g in self.graph.get(f,[]):visit(g,path|{f})
  visit('main',set())
  used={name for _,name in self.a.fix}
  for l,b in self.data.items():
   if l in used:self.label(l);self.a.code.extend(b)
  if relax:shorten_branches(self.a)
  return self.a.finish()
def compile_file(path,name=None,overlay=False,relax=True):
 # Host preprocessor only; target code is emitted by this compiler, not host GCC.
 src=subprocess.run(['cpp','-P','-nostdinc','-I',str(ROOT/'include'),str(path)],check=True,capture_output=True,text=True).stdout
 rt=subprocess.run(['cpp','-P','-nostdinc','-I',str(ROOT/'include'),str(ROOT/'runtime.c')],check=True,capture_output=True,text=True).stdout
 tree=c_parser.CParser().parse(rt+'\n'+src,filename=str(path));return Compiler(lower(tree)).finish(name or path.stem,overlay,relax)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--name');a=p.parse_args();data=compile_file(a.source,a.name);a.output.write_bytes(data);print(f'{a.output}: {len(data)-8} bytes native image')
if __name__=='__main__':main()
