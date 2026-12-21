/* G-Shell: separately linked native process leader. No ROM shell dispatch. */
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include "shell_path.h"
static char line[38],path[38];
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
    int v=0;if(!*s)return -1;
    while(*s){if(*s<'0'||*s>'9'||v>3276)return -1;v=(v<<3)+(v<<1)+(*s++-'0');}
    return v;
}
static int launch_error(int p){
    return error(p==SPAWN_NOMEM?"Out of memory":p==SPAWN_NODESC?"Process table full":p==SPAWN_FRAGMENTED?"Memory fragmented":"Cannot launch");
}
static unsigned char restore_colors=1;
/* V11 M3c: mirror of this session's automatic backing policy. The kernel
   clears the policy at every group start, and only the session root may set
   it, so the mirror starts off and changes only after the kernel accepts. */
static unsigned char autoswap;
static char catbuf[33];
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
    if(!bg){
        if(!strcmp(cmd,"help")){puts("cd pwd ls mkdir cat\nrm rmdir rename\nrestore\nstatus\necho clear\njobs wait exit\nswap [on|off]\nrestart [/path]\nsh FILE | < > >>\nPATH: /usr/local/bin\n      /usr/bin\ncmd & (no args)");return 0;}
        if(!strcmp(cmd,"echo")){puts(arg);return 0;}
        if(!strcmp(cmd,"clear")){gb_console_reset();return 0;}
        if(!strcmp(cmd,"exit") && !*arg){exiting=1;return 0;}
        if(!strcmp(cmd,"restart")){
            gb_init_switch(*arg?INIT_REPLACE:INIT_RESTART,arg);
            return error("Restart denied");
        }
        if(!strcmp(cmd,"status")){print_uint(status);putchar(10);return status;}
        if(!strcmp(cmd,"cd"))return chdir(*arg?arg:"/home")?error("cd failed"):0;
        if(!strcmp(cmd,"pwd")){gb_console_pwd();putchar(10);return 0;}
        if(!strcmp(cmd,"ls"))return gb_console_list(*arg?arg:".")?error("ls failed"):0;
        if(!strcmp(cmd,"rename")){
            end=arg;while(*end && *end!=' ')++end;
            if(!*end)return error("rename PATH NAME");
            *end++=0;while(*end==' ')++end;
            return *arg&&*end&&!gb_rename(arg,end)?0:error("rename failed");
        }
        if(!strcmp(cmd,"rmdir"))return *arg&&!gb_rmdir(arg)?0:error("rmdir failed");
        if(!strcmp(cmd,"rm"))return *arg&&!gb_unlink(arg)?0:error("rm failed");
        if(!strcmp(cmd,"restore"))return *arg&&!gb_restore(arg)?0:error("restore failed");
        if(!strcmp(cmd,"mkdir"))return *arg&&!mkdir(arg)?0:error("mkdir failed");
        if(!strcmp(cmd,"cat")){
            int fd,n=0,j;unsigned int left=608;
            if(!*arg)return error("cat FILE");
            fd=gb_raw_open(arg);if(fd<0)return error("open failed");
            while(left && (n=gb_raw_read(fd,catbuf,left<32?left:32))>0){
                for(j=0;j<n;++j)if((catbuf[j]<32 || catbuf[j]>=127) && catbuf[j]!=10)catbuf[j]='.';
                catbuf[n]=0;gb_puts(catbuf);
                left-=n;
            }
            gb_raw_close(fd);putchar(10);if(!left)puts("Output limit");return n<0?error("read failed"):0;
        }
        if(!strcmp(cmd,"jobs")){
            for(i=next_job(0);i>0;i=next_job(i)){
                print_uint(i);rc=proc_info(i,PROC_STATE);
                puts(rc==PROC_STATE_SUSPENDED?" swapped":rc?" running":" done");
            }
            return 0;
        }
        if(!strcmp(cmd,"swap")){
            /* Re-asserting the mirror reads the kernel mode without changing it. */
            i=autoswap;
            if(*arg){i=!strcmp(arg,"on");if(!i&&strcmp(arg,"off"))return error("swap [on|off]");}
            if(proc_swap_policy(i)<0)return error("Swap denied");
            autoswap=i;puts(i?"Auto swap on":"Auto swap off");return 0;
        }
        if(!strcmp(cmd,"wait")){
            p=parse_pid(arg);if(p<0)return error("wait PID");
            if(p<2||proc_info(p,PROC_PARENT)!=me)return error("No such job");
            rc=waitpid(p);return rc<0?error("wait failed"):rc;
        }
    }
external:
    if(!shell_path(cmd,path))return error("Command not found");
    /* Report completed jobs and release their slots before launching. */
    for(i=next_job(0);i>0;i=next_job(i))if(!proc_info(i,PROC_STATE)){
        rc=waitpid(i);print_uint(i);print(" exit ");print_uint(rc);putchar(10);
    }
    if(bg){
        if(*arg)return error("BG args unsupported");
        p=spawn(path);if(p<0)return gb_raw_resolve(path)<0?error("Command not found"):launch_error(p);
        print_uint(p);puts(" started");yield();return 0;
    }
    p=spawn_fg(path,arg);if(p<0)return p==SPAWN_NOTFOUND?error("Command not found"):launch_error(p);
    restore_colors=1;
    rc=waitpid(p);return rc<0?error("wait failed"):rc;
}
int main(void){
    int n;
    me=getpid();gb_console_session(1);puts("G-Shell ready.");puts("help / exit");
    for(;;){
        if(gb_console_readline(line,"G-Shell  /usr/bin",restore_colors)<0)break;
        restore_colors=0;
        if(*line){gb_puts("> ");puts(line);}
        status=execute(line);
        if(exiting)break;
        yield();
    }
    /* Identity is read and used with no scheduling point in between. */
    while((n=next_job(0))>0){proc_kill_gen(n,proc_info(n,PROC_GENERATION));waitpid(n);}
    gb_console_reset();puts("G-Shell closed.");return 0;
}
