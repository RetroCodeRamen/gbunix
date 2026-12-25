/* Independent compact factory recovery. No child launches, hooks or shell
 * dispatch in the privileged entry. The legacy monitor remains an exit path. */
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
#include <stdio.h>
#include <string.h>

static char line[GB_LINE_MAX+1], buf[33], old[225], data[225];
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

/* Split exactly one path/name argument. Remaining bytes are literal text. */
static char *split(char *p){
    while(*p && *p!=' ')++p;
    if(*p)*p++=0;
    while(*p==' ')++p;
    return p;
}
static int touch_file(const char *path){
    int fd=gb_raw_open(path);
    if(fd>=0){gb_raw_close(fd);return 0;}
    return gb_replace_if(path,"",0,0,GB_ABSENT);
}
static int add_text(const char *path,const char *text){
    int fd=gb_raw_open(path),n;
    unsigned int k=strlen(text);
    if(fd<0)return gb_replace_if(path,text,k,0,GB_ABSENT);
    n=gb_raw_read(fd,old,sizeof(old));
    gb_raw_close(fd);
    if(n<0 || n+k>GB_REPLACE_MAX)return -1;
    memcpy(data,old,n);memcpy(data+n,text,k);
    return gb_replace_if(path,data,n+k,old,n);
}

int main(void){
    char *cmd,*arg,*extra;
    unsigned char first=1;
    gb_console_reset();
    puts("Factory recovery");
    puts("help / exit");
    while(gb_console_readline(line,"Recovery",first)>=0){
        first=0;
        cmd=line;
        while(*cmd==' ')++cmd;
        arg=split(cmd);
        if(!*cmd)continue;
        gb_console_reset();
        if(!strcmp(cmd,"help")){
            puts("ls [PATH] / cd PATH");
            puts("pwd / cat FILE");
            puts("status / df / clear");
            puts("mkdir / rmdir / rename");
            puts("write / append / touch");
            puts("restore PATH / rm PATH");puts("restore yes");
            puts("  Factory boot next");
            puts("reset erase: WIPE");
            puts("reboot yes / exit");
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
        }else if(!strcmp(cmd,"df")){
            print_uint(storage_used());gb_putc(47);print_uint(storage_capacity());puts(" blocks");
        }else if(!strcmp(cmd,"mkdir")){
            puts(*arg && !mkdir(arg)?"Saved":"mkdir refused");
        }else if(!strcmp(cmd,"rmdir")){
            puts(*arg && !gb_rmdir(arg)?"Removed":"rmdir refused");
        }else if(!strcmp(cmd,"rename")){
            extra=split(arg);puts(*arg && *extra && !gb_rename(arg,extra)?"Renamed":"Rename refused");
        }else if(!strcmp(cmd,"write")){
            extra=split(arg);puts(*arg && !gb_replace(arg,extra,strlen(extra))?"Saved":"Write refused");
        }else if(!strcmp(cmd,"append")){
            extra=split(arg);puts(*arg && !add_text(arg,extra)?"Saved":"Append refused");
        }else if(!strcmp(cmd,"touch")){
            puts(*arg && !touch_file(arg)?"Saved":"Touch refused");
        }else if(!strcmp(cmd,"reboot")){
            if(strcmp(arg,"yes"))puts("Type reboot yes");
            else if(gb_recovery_reboot())puts("Reboot refused");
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
