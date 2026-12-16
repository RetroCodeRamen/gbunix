"""Compile-time specialization of literal printf-family formats (not varargs ABI)."""
import ast,json
from pycparser import c_ast as C,c_parser

def lower(tree):
    generated=[]
    class Walk(C.NodeVisitor):
        def visit_FuncCall(self,n):
            self.generic_visit(n)
            if not isinstance(n.name,C.ID) or n.name.name not in ('printf','sprintf','snprintf'):return
            name=n.name.name; args=list(n.args.exprs) if n.args else []
            prefix={'printf':0,'sprintf':1,'snprintf':2}[name]
            if len(args)<=prefix or not isinstance(args[prefix],C.Constant) or args[prefix].type!='string':
                raise ValueError(name+' requires a literal format string')
            fmt=ast.literal_eval(args[prefix].value)
            if '\0' in fmt:raise ValueError('embedded NUL in format')
            seq=[]; literal=''; i=0; conversions=[]
            while i<len(fmt):
                c=fmt[i];i+=1
                if c!='%':literal+=c;continue
                if i==len(fmt):raise ValueError('incomplete printf format')
                c=fmt[i];i+=1
                if c=='%':literal+='%';continue
                if c not in 'scudixX':raise ValueError('unsupported printf conversion %'+c)
                if literal:seq.append(('text',literal));literal=''
                seq.append(('arg',len(conversions)));conversions.append(c)
            if literal:seq.append(('text',literal))
            if len(args)!=prefix+1+len(conversions):raise ValueError('printf argument count mismatch')
            fname='__gb_format_'+str(len(generated));params=[];body=[]
            if prefix:params.append('char *dest')
            if prefix==2:params.append('unsigned int cap')
            elif prefix==1:body.append('unsigned int cap=65535;')
            else:body.extend(['char *dest=0;','unsigned int cap=0;'])
            for j,c in enumerate(conversions):params.append(('const char *' if c=='s' else 'unsigned int ')+f'v{j}')
            body.append('unsigned int pos=0;')
            console=1 if prefix==0 else 0
            def call(fn,rest):body.append(f'pos += {fn}(dest,cap,pos,{console},{rest});')
            for kind,val in seq:
                if kind=='text':call('fmt_text',json.dumps(val,ensure_ascii=True))
                else:
                    c=conversions[val];arg=f'v{val}'
                    if c=='s':call('fmt_text',arg)
                    elif c=='c':call('fmt_char',arg)
                    else:call('fmt_number',f'{arg},{16 if c in "xX" else 10},{int(c in "di")},{int(c=="X")}')
            if prefix:body.append('if(cap) { if(pos<cap) dest[pos]=0; else dest[cap-1]=0; }')
            body.append('return pos;')
            generated.append('int '+fname+'('+(','.join(params) or 'void')+'){'+''.join(body)+'}')
            n.name.name=fname;n.args=C.ExprList(args[:prefix]+args[prefix+1:]) if prefix+len(conversions) else None
    Walk().visit(tree)
    if generated:tree.ext.extend(c_parser.CParser().parse('\n'.join(generated)).ext)
    return tree
