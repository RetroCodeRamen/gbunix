/* G-Shell: separately linked native process leader. No ROM shell dispatch. */
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static char line[38],path[38];
static int status;
static unsigned char exiting;
static unsigned char jobs[5];
static void title(void){
    const char *s="G-Shell  /usr/bin";
    unsigned char i;
    for(i=0;i<20;++i)gb_cell(0,i,*s?*s++:' ');
    for(i=0;i<20;++i)gb_cell(1,i,'-');
}
static int error(const char *s){puts(s);return 2;}
static int find(const char *cmd){
    const char *q=cmd;char *d=path;
    while(*q && *q!='/')++q;
    if(*q){while((*d++=*cmd++));return gb_raw_resolve(path)>=0;}
    if(strlen(cmd)>11)return 0;
    q="/usr/bin/";while(*q)*d++=*q++;while((*d++=*cmd++));
    return gb_raw_resolve(path)>=0;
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
    arg=cmd;while(*arg && *arg!=' ')++arg;
    if(*arg)*arg++=0;
    while(*arg==' ')++arg;
    if(!bg){
        if(!strcmp(cmd,"help")){puts("cd pwd ls mkdir cat");puts("echo clear status");puts("jobs wait exit");puts("PATH=/usr/bin");puts("cmd & (no args)");return 0;}
        if(!strcmp(cmd,"echo")){puts(arg);return 0;}
        if(!strcmp(cmd,"clear"))return 0;
        if(!strcmp(cmd,"exit") && !*arg){exiting=1;return 0;}
        if(!strcmp(cmd,"status")){print_uint(status);putchar(10);return status;}
        if(!strcmp(cmd,"cd"))return chdir(*arg?arg:"/home")?error("cd failed"):0;
        if(!strcmp(cmd,"pwd")){gb_console_pwd();putchar(10);return 0;}
        if(!strcmp(cmd,"ls"))return gb_console_list(*arg?arg:".")?error("ls failed"):0;
        if(!strcmp(cmd,"mkdir"))return *arg&&!mkdir(arg)?0:error("mkdir failed");
        if(!strcmp(cmd,"cat")){
            char buf[32];int fd,n=0,j;unsigned int left=608;
            if(!*arg)return error("cat FILE");
            fd=open(arg,O_RDONLY);if(fd<0)return error("open failed");
            while(left && (n=read(fd,buf,sizeof(buf)))>0){
                for(j=0;j<n;++j)putchar(buf[j]>=32 && buf[j]<127 || buf[j]==10?buf[j]:'.');
                left-=n;
            }
            close(fd);putchar(10);if(!left)puts("Output limit");return n<0?error("read failed"):0;
        }
        if(!strcmp(cmd,"jobs")){
            for(i=2;i<=PROC_MAX;++i)if(jobs[i]){
                print_uint(i);puts(proc_info(i,PROC_STATE)?" running":" done");
            }
            return 0;
        }
        if(!strcmp(cmd,"wait")){
            if(arg[0]<'2'||arg[0]>'4'||arg[1])return error("wait PID (2-4)");
            p=arg[0]-'0';if(!jobs[p])return error("No such job");
            rc=waitpid(p);jobs[p]=0;return rc<0?error("wait failed"):rc;
        }
    }
    if(!find(cmd))return error("Command not found");
    /* A legacy background slot may be reused once exited. Reap first. */
    for(i=2;i<=PROC_MAX;++i)if(jobs[i]&&!proc_info(i,PROC_STATE)){
        rc=waitpid(i);jobs[i]=0;print_uint(i);print(" exit ");print_uint(rc);putchar(10);
    }
    if(bg){
        if(*arg)return error("BG args unsupported");
        p=spawn(path);if(p<0)return error("Cannot launch");
        jobs[p]=1;print_uint(p);puts(" started");yield();return 0;
    }
    p=spawn_fg(path,arg);if(p<0)return error("Cannot launch");
    jobs[p]=0;rc=waitpid(p);return rc<0?error("wait failed"):rc;
}
int main(void){
    unsigned char n;int c;
    gb_console_reset();puts("G-Shell ready.");puts("help / exit");
    for(;;){
        gb_clear();title();gb_refresh();n=0;
        while((c=gb_getchar())>=0 && c!=10)if(n<37)line[n++]=c;
        if(c<0)break;
        line[n]=0;
        gb_console_reset();
        status=execute(line);
        if(exiting)break;
        yield();
    }
    for(n=2;n<=PROC_MAX;++n)if(jobs[n]&&proc_info(n,PROC_STATE)){proc_kill(n);waitpid(n);}
    gb_console_reset();puts("G-Shell closed.");return 0;
}
