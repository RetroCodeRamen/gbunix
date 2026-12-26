/* G-Shell: separately linked native process leader. No ROM shell dispatch. */
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include "shell_path.h"
#include "streams.h"
static char line[GB_LINE_MAX+1],path[GB_PATH_MAX+1];
static int status;
static unsigned char exiting;
static int me;
static int error(const char *s){puts(s);return 2;}
/* Background jobs are exactly this shell's own children (the kernel records
   ownership); enumerate them by PID, with no job table or PID-range bound. */
static int next_job(int p){
    while((p=proc_next(p))>0)if(proc_info(p,PROC_PARENT)==me)return p;
    return -1;
}
static int parse_pid(const char *s){
    unsigned int v=0;unsigned char c;if(!*s)return -1;
    while((c=*s++)){c-='0';if(c>9||v>3276)return -1;v=(v<<3)+(v<<1)+c;}
    return v;
}
/* Prepend s at tp, right to left; 0 when the text would pass lim. */
static char *tp,*lim;
static unsigned char put(const char *s){
    const char *e=s+strlen(s);
    while(e!=s){if(tp==lim)return 0;*--tp=*--e;}
    return 1;
}
/* C-017f: a job is runnable as soon as spawn returns, so a timer tick
   between two writes could put its output inside "N started". Number, text
   and line feed go out in one gb_puts (puts would add the line feed in a
   second write). num holds 10 digits (a 32-bit int) and the longest suffix,
   " started\n". Every number G-Shell prints comes through here, so the
   library print_uint is not linked. */
static char num[20];
static void report(unsigned int n,const char *s){
    unsigned int q;
    *(tp=num+sizeof num-1)=0;lim=num;put(s);
    do{q=0;while(n>9){n-=10;++q;}*--tp='0'+n;n=q;}while(n);
    gb_puts(tp);
}
static int launch_error(int p){
    return error(p==SPAWN_NOMEM?"Out of memory":p==SPAWN_NODESC?"Process table full":p==SPAWN_FRAGMENTED?"Memory fragmented":"Cannot launch");
}
/* V11 M4b: kill [-INT|-TERM|-KILL|-N] PID. Plain kill is SIGKILL: the
   uncatchable force-stop (status 137). One proc_signal call reads nothing
   twice: the generation is read and checked against the same descriptor by
   the kernel, so a stale PID is refused and never reaches a different process
   (within a session PIDs are never reissued: births stop before PID_MAX).
   -0 probes identity and authority only. The kernel alone decides authority
   and which numbers are signals; PID 1 and the shell itself are refused.
   Statics, not locals: SDCC's SM83 frame code would be far larger. */
static char *ka;
static int ks,kp,kc;
static const char *const killerr[4]={"kill failed","No such job","Not permitted","Already done"};
static int kill_cmd(void){
    char *n;
    ks=SIGKILL;
    if(*ka=='-'){
        n=++ka;
        while(*ka>' ')++ka;
        if(*ka)*ka++=0;
        ks=!strcmp(n,"INT")?SIGINT:!strcmp(n,"TERM")?SIGTERM:!strcmp(n,"KILL")?SIGKILL:parse_pid(n);
        while(*ka==' ')++ka;
        if(ks<0)*ka=0;
    }
    if((kp=parse_pid(ka))<1)return error("kill [-SIG] PID");
    kc=proc_signal(kp,proc_info(kp,PROC_GENERATION),ks);
    return kc?error(killerr[~kc&3]):0;
}
/* V11 M4b: a finished job shows the status wait will return; a live one
   shows whether a caught signal is still pending (the next one escalates). */
static void jobs(void){
    int i,st;
    for(i=next_job(0);i>0;i=next_job(i)){
        st=proc_info(i,PROC_STATE);
        report(i,st==PROC_STATE_SUSPENDED?" swapped":st?" running":" done ");
        if(!st)report(proc_info(i,PROC_EXIT),"");
        else if(proc_info(i,PROC_SIGNALS)&(SIGF_INT|SIGF_TERM))print(" pending");
        putchar(10);
    }
}
/* Built-in names in B_* order: one lookup instead of a strcmp per name.
   C-053: ls is not a built-in. The name finds /usr/bin/ls on PATH like any
   program, which lists in columns (the kernel list printed one per line). */
static const char builtins[]="help\0echo\0clear\0exit\0restart\0status\0cd\0pwd\0rename\0rmdir\0rm\0"
    "restore\0mkdir\0cat\0jobs\0swap\0kill\0wait\0";
enum{B_HELP,B_ECHO,B_CLEAR,B_EXIT,B_RESTART,B_STATUS,B_CD,B_PWD,B_RENAME,B_RMDIR,B_RM,
     B_RESTORE,B_MKDIR,B_CAT,B_JOBS,B_SWAP,B_KILL,B_WAIT};
static unsigned char builtin(const char *c){
    const char *t=builtins;unsigned char k=0;
    for(;*t;++k){if(!strcmp(c,t))break;while(*t++);}
    return k;
}
/* B_RMDIR..B_MKDIR, in order: one call site for the four path built-ins. */
static int (*const pathop[4])(const char *)={gb_rmdir,gb_unlink,gb_restore,mkdir};
static unsigned char restore_colors=1;
/* V11 M3c: mirror of this session's automatic backing policy. The kernel
   clears the policy at every group start, and only the session root may set
   it, so the mirror starts off and changes only after the kernel accepts. */
static unsigned char autoswap;
/* C-041: the cat name runs the full program, which shows the whole file.
   "-v " (display mode: dots, open failed, final newline) goes into the
   three line bytes before the argument, which only held the "cat" name;
   -1 asks execute to launch it. Without /usr/bin/cat, the recovery
   fallback shows as many bytes as the console keeps (C-021): kc reaches 0
   only when one more byte exists. Shares the kill statics. */
static unsigned char catc;
static const char catpath[]="/usr/bin/cat";
static int cat_cmd(void){
    if(gb_raw_resolve(catpath)>=0){*--ka=' ';*--ka='v';*--ka='-';return -1;}
    if(!*ka)return error("cat FILE");
    if((kp=gb_raw_open(ka))<0)return error("open failed");
    kc=gb_console_size(GB_CONSOLE_COLS)*gb_console_size(GB_CONSOLE_KEPT)+1;
    while(gb_raw_read(kp,&catc,1)>0 && --kc)
        putchar(catc!=10 && (unsigned char)(catc-32)>94?'.':catc);
    gb_raw_close(kp);putchar(10);if(!kc)puts("Output limit");return 0;
}
static int execute(char *cmd){
    char *arg,*end;int p,i,rc,bg=0;
    while(*cmd==' ')++cmd;
    if(!*cmd)return status;
    end=cmd+strlen(cmd);
    while(end>cmd && end[-1]==' ')*--end=0;
    if(end>cmd && end[-1]=='&'){
        *--end=0;while(end>cmd && end[-1]==' ')*--end=0;bg=1;
    }
    /* Keep the complete expression intact for the independent command runner. */
    for(arg=cmd;*arg;++arg)if(*arg=='|'||*arg=='<'||*arg=='>'){
        if(bg)return error("Foreground only");
        arg=cmd;cmd=(char *)"/usr/bin/sh";goto external;
    }
    arg=cmd;while(*arg && *arg!=' ')++arg;
    if(*arg)*arg++=0;
    while(*arg==' ')++arg;
    if(!bg)switch(i=builtin(cmd)){
    case B_HELP:puts("cd pwd ls mkdir cat\nrm rmdir rename\nrestore\nstatus\necho clear\njobs wait kill exit\nswap [on|off]\nrestart [/path]\nsh FILE | < > >>\nPATH: /usr/local/bin\n      /usr/bin\ncmd & (no args)");return 0;
    case B_ECHO:puts(arg);return 0;
    case B_CLEAR:gb_console_reset();return 0;
    case B_EXIT:if(*arg)break;exiting=1;return 0;
    case B_RESTART:
        gb_init_switch(*arg?INIT_REPLACE:INIT_RESTART,arg);
        return error("Restart denied");
    case B_STATUS:report(status,"\n");return status;
    case B_CD:if(chdir(*arg?arg:"/home"))goto failed;return 0;
    case B_PWD:gb_console_pwd();putchar(10);return 0;
    case B_RENAME:
        end=arg;while(*end && *end!=' ')++end;
        if(!*end)return error("rename PATH NAME");
        *end++=0;while(*end==' ')++end;
        if(*arg&&*end&&!gb_rename(arg,end))return 0;
        goto failed;
    case B_RMDIR:case B_RM:case B_RESTORE:case B_MKDIR:
        if(*arg&&!pathop[i-B_RMDIR](arg))return 0;
    failed:
        /* C-014c "<command> failed": cmd is the NUL-terminated name. */
        print(cmd);return error(" failed");
    case B_CAT:
        ka=arg;if((rc=cat_cmd())>=0)return rc;
        arg=ka;cmd=(char *)catpath;goto external;
    case B_JOBS:jobs();return 0;
    case B_SWAP:
        /* Re-asserting the mirror reads the kernel mode without changing it. */
        i=autoswap;
        if(*arg){i=!strcmp(arg,"on");if(!i&&strcmp(arg,"off"))return error("swap [on|off]");}
        if(proc_swap_policy(i)<0)return error("Swap denied");
        autoswap=i;puts(i?"Auto swap on":"Auto swap off");return 0;
    case B_KILL:ka=arg;return kill_cmd();
    case B_WAIT:
        p=parse_pid(arg);if(p<0)return error("wait PID");
        if(p<2||proc_info(p,PROC_PARENT)!=me)return error(killerr[1]);
        goto waited;
    }
external:
    if(!shell_path(cmd,path))goto notfound;
    /* Report completed jobs and release their slots before launching. */
    for(i=next_job(0);i>0;i=next_job(i))if(!proc_info(i,PROC_STATE)){
        rc=waitpid(i);report(i," exit ");report(rc,"\n");
    }
    if(bg){
        if(*arg)return error("BG args unsupported");
        p=spawn(path);if(p<0){if(gb_raw_resolve(path)<0)goto notfound;return launch_error(p);}
        report(p," started\n");yield();return 0;
    }
    p=spawn_fg(path,arg);if(p<0){if(p==SPAWN_NOTFOUND)goto notfound;return launch_error(p);}
    restore_colors=1;
    /* One wait and one "Command not found" site each (bank space). */
waited:
    rc=waitpid(p);return rc<0?error("wait failed"):rc;
notfound:
    return error("Command not found");
}
/* C-052: the readline title is "G-Shell  " plus the current directory,
   rebuilt before every read so it follows cd. It is at most
   gb_console_size(GB_CONSOLE_COLS) cells (20 on the Game Boy), capped at
   GB_PATH_MAX, because path holds it. A longer directory keeps its rightmost
   part behind "...", trimmed from the left: "G-Shell  ..." then the last
   (width - 12) characters. The path comes from the same dir_next parent walk
   as pwd.c, built right to left in path (free until execute runs) with line
   (free until readline) as the entry (GB_NAME_MAX+2 bytes). A failed walk
   shows the part read so far. The prepend helper put, on statics (tp, lim),
   keeps this inside G-Shell's 4 KiB bank. */
#define TITLE_W (gb_console_size(GB_CONSOLE_COLS)>GB_PATH_MAX?GB_PATH_MAX:gb_console_size(GB_CONSOLE_COLS))
static const char *cwd_title(void){
    int p=255;
    *(tp=path+TITLE_W)=0;lim=path+9;
    do{
        if((p=dir_next(-1,p,line))<0)break;
        if(!put(line)||!put("/")){tp=path+12;put("...");break;}
    }while(p!=255);
    lim=path;
    if(!*tp)put("/");
    put("G-Shell  ");
    return tp;
}
int main(void){
    int n;
    me=getpid();gb_console_session(1);puts("G-Shell ready.");puts("help / exit");
    for(;;){
        if(gb_console_readline(line,cwd_title(),restore_colors)<0)break;
        restore_colors=0;
        if(*line){gb_puts("> ");puts(line);}
        status=execute(line);
        if(exiting)break;
        yield();
    }
    /* Only this shell reaps its children, so the generation read here still
       names the same job when proc_kill_gen checks it, even if the shell is
       preempted in between (V11 M4b audit). Forced stop: 143, uncatchable. */
    while((n=next_job(0))>0){proc_kill_gen(n,proc_info(n,PROC_GENERATION));waitpid(n);}
    gb_console_reset();puts("G-Shell closed.");return 0;
}
