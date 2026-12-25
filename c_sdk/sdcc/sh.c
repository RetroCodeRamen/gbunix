/* Native G-Shell command runner. One line in memory, no payload spooling. */
#include "gbunix.h"
#include "process.h"
#include "streams.h"
#include "shell_args.h"
#include "shell_path.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static char block[64];
static char line[GB_LINE_MAX+1],path[2][GB_PATH_MAX+1],*arg[2],*in,*out,*right;
static int script_id=-1;
static unsigned char append;
static char *skip(char *s){while(*s==' ')++s;return s;}
static char *trim(char *s){
    char *end=s+strlen(s);
    while(end>s && end[-1]==' ')*--end=0;
    return skip(s);
}
static int stage(char *s,unsigned char i){
    char *p;
    s=trim(s);if(!*s)return 0;
    p=s;
    while(*p && *p!=' ')++p;
    if(*p)*p++=0;
    arg[i]=skip(p);
    return shell_path(s,path[i]);
}
static int parse(void){
    char *p=line,*q; unsigned char op;
    in=out=right=0;append=0;
    while(*p){
        op=*p;
        if(op=='&')return 0;
        if(op!='|' && op!='<' && op!='>'){++p;continue;}
        *p++=0;
        if(op=='|'){
            if(right||out)return 0;
            right=p;continue;
        }
        if(op=='<'){
            if(in||right)return 0;
            in=p;
        }else{
            if(out)return 0;
            if(*p=='>'){++p;append=1;}
            out=p;
        }
    }
    if(in)in=trim(in);
    if(out)out=trim(out);
    q=in;
    for(op=0;op<2;++op,q=out){
        if(!q)continue;
        if(!*q)return 0;
        while(*q)if(*q++==' ')return 0;
    }
    return stage(line,0) && (!right||stage(right,1));
}
/* Resolve before truncating. Protect explicit inputs, script and executable
 * aliases, including relative spellings of the same record. */
static int conflicts(int id,unsigned char i){
    char *p=arg[i],*q;
    if(gb_raw_resolve(path[i])==id)return 1;
    while(*p){
        q=p;while(*q && *q!=' ')++q;
        if(*q)*q++=0;
        if(gb_raw_resolve(p)==id)return 1;
        p=skip(q);
    }
    return 0;
}
static int run(void){
    int a=0,b=0,r=-1,w=-1,id,rc,first;
    char *p=trim(line);
    if(!*p||*p=='#')return 0;
    if(!parse())goto fail;
    if(!right&&!in&&!out){
        if(!strcmp(path[0],"/usr/bin/cd"))return chdir(*arg[0]?arg[0]:"/home")?2:0;
        if(!strcmp(path[0],"/usr/bin/mkdir"))return mkdir(arg[0])?2:0;
    }
    if(!strcmp(path[0],"/usr/bin/sh") || !strcmp(path[0],"/usr/local/bin/sh") || (right && (!strcmp(path[1],"/usr/bin/sh") || !strcmp(path[1],"/usr/local/bin/sh"))))goto fail;
    if(in){
        if(gb_raw_resolve(in)==gb_raw_resolve("/dev/zero"))goto fail;
        r=gb_raw_open(in);if(r<0)goto fail;
    }
    /* Staged children cannot execute until stream_bind commits their routes. */
    if(right){
        a=spawn_stage(path[0],arg[0],0);if(a<0)goto fail;
    }
    b=(right||in||out)?spawn_stage(path[right!=0],arg[right!=0],1):spawn_fg(path[0],arg[0]);if(b<0)goto fail;
    if(out){
        id=gb_raw_resolve(out);
        if(id>=0 && (id==script_id || (in && id==gb_raw_resolve(in)) ||
           conflicts(id,0) || (right && conflicts(id,1))))goto fail;
        w=gb_raw_create(out);if(w<0)goto fail;
        if((append?gb_raw_end(w):gb_raw_truncate(w))<0)goto fail;
    }
    if((right||in||out) && stream_bind(a,b,r,w)<0)goto fail;
    if(r>=0)gb_raw_close(r);
    if(w>=0)gb_raw_close(w);
    rc=waitpid(b);
    if(a){
        first=waitpid(a);
        if(!rc && first!=141)rc=first;
    }
    return rc<0?2:rc;
fail:
    if(b>0){proc_kill(b);waitpid(b);}
    if(a>0){proc_kill(a);waitpid(a);}
    if(r>=0)gb_raw_close(r);
    if(w>=0)gb_raw_close(w);
    puts("sh: command failed");return 2;
}
int main(void){
    const char *s=shell_args();
    unsigned char n=0,op=0,ch=0,i=0,used=0;int fd,rc=0;
    while(*s){
        ch=*s++;if(ch=='|'||ch=='<'||ch=='>')op=1;
        line[n++]=ch;
    }
    line[n]=0;
    if(op)return run();
    script_id=gb_raw_resolve(line);
    if(script_id<0||script_id==gb_raw_resolve("/dev/zero")||(fd=gb_raw_open(line))<0){
        puts("sh FILE");return 2;
    }
    n=0;
    for(;;){
        if(i==used){
            rc=gb_raw_read(fd,block,sizeof(block));
            if(rc<0)break;
            used=rc;i=0;
        }
        if(used)ch=block[i++];
        if(!used||ch==10){
            if(n && line[n-1]==13)--n;
            line[n]=0;
            if(!strcmp(line,"exit")){gb_raw_close(fd);return 0;}
            if(n){int result=run();if(result){gb_raw_close(fd);return result;}}
            if(!used){gb_raw_close(fd);return 0;}
            n=0;yield();
        }else{
            if(n==GB_LINE_MAX||ch==0||(ch<32 && ch!=13)||ch>126||(n&&line[n-1]==13))break;
            line[n++]=ch;
        }
    }
    gb_raw_close(fd);puts("sh: bad line");return 2;
}
