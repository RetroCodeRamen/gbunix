/* Independent compact factory recovery. No child launches, hooks or shell
 * dispatch in the privileged entry. The legacy monitor remains an exit path. */
#include "gbunix.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>

static char line[38], buf[33];
static const char factory[]="shell=factory";

static void read_file(const char *path){
    int fd,n=0,i;
    unsigned int left=560;
    if(!*path){puts("cat FILE");return;}
    fd=gb_raw_open(path);
    if(fd<0){puts("Open failed");return;}
    while(left && (n=gb_raw_read(fd,buf,left<32?left:32))>0){
        for(i=0;i<n;++i){
            unsigned char c=buf[i];
            if((c<32 || c>=127) && c!=10)buf[i]='.';
        }
        buf[n]=0;
        gb_puts(buf);
        left-=n;
    }
    gb_raw_close(fd);
    gb_putc(10);
    if(n<0)puts("Read failed");
    else if(!left)puts("Output limit");
}

int main(void){
    char *cmd,*arg;
    unsigned char first=1;
    gb_console_reset();
    puts("Factory recovery");
    puts("help / exit");
    while(gb_console_readline(line,"Recovery",first)>=0){
        first=0;
        cmd=line;
        while(*cmd==' ')++cmd;
        arg=cmd;
        while(*arg && *arg!=' ')++arg;
        if(*arg)*arg++=0;
        while(*arg==' ')++arg;
        if(!*cmd)continue;
        gb_console_reset();
        if(!strcmp(cmd,"help")){
            puts("ls [PATH] / cd PATH");
            puts("pwd / cat FILE");
            puts("status / clear");
            puts("restore PATH / rm PATH");puts("restore yes");
            puts("  Factory boot next");
            puts("reset erase: WIPE");
            puts("exit: ROM monitor");
        }else if(!strcmp(cmd,"exit") && !*arg)break;
        else if(!strcmp(cmd,"clear")){}
        else if(!strcmp(cmd,"ls")){
            if(gb_console_list(*arg?arg:"."))puts("List failed");
        }else if(!strcmp(cmd,"cd")){
            if(!*arg || chdir(arg))puts("cd failed");
            else{gb_console_pwd();gb_putc(10);}
        }else if(!strcmp(cmd,"pwd")){
            gb_console_pwd();gb_putc(10);
        }else if(!strcmp(cmd,"cat")){
            read_file(arg);
        }else if(!strcmp(cmd,"status")){
            gb_puts("Boot reason ");print_uint(gb_init_info(INIT_REASON));gb_putc(10);
            gb_puts("Shell exit ");print_uint(gb_init_info(INIT_EXIT));gb_putc(10);
        }else if(!strcmp(cmd,"restore") && !strcmp(arg,"yes")){
            if(gb_replace("/etc/init.conf",factory,sizeof(factory)-1))puts("Restore refused");
            else puts("Factory boot set.\nReset to apply.");
        }else if(!strcmp(cmd,"restore")){
            if(!*arg||gb_restore(arg))puts("Restore refused");else puts("Factory restored");
        }else if(!strcmp(cmd,"rm")){
            if(!*arg||gb_unlink(arg))puts("Remove refused");else puts("Removed");
        }else if(!strcmp(cmd,"reset")){
            if(strcmp(arg,"erase"))puts("ALL files lost.\nType reset erase.");
            else if(gb_factory_reset(0x4652u))puts("Reset refused");
        }else puts("Unknown. Type help");
    }
    gb_console_reset();
    puts("ROM repair monitor");
    return 0;
}
