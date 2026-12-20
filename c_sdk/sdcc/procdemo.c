/* Relocatable IPC demo: the peer is an ordinary runtime child. */
#include <stdio.h>
#include "process.h"
#include "shell_args.h"
int main(void){
    int p,n;
    if(*shell_args()){
        p=proc_info(getpid(),PROC_PARENT);
        if(p<=0)return 1;
        puts("P2: start");
        n=recv_wait();if(n!=42)return 2;
        if(send(p,n+1))return 3;
        if(yield())return 4;
        puts("P2: exit");
        return 7;
    }
    puts("P1: start");
    p=spawn_fg("/usr/bin/procdemo","peer");if(p<0)return 2;
    if(send(p,42))return 3;
    n=recv_wait();if(n!=43)return 4;
    if(waitpid(p)!=7)return 6;
    puts("P1: reply 43");
    puts("P1: peer exit 7");
    return 0;
}
