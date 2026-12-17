#include <stdio.h>
#include "process.h"
int main(void){
    int n;
    if(getpid()!=1)return 1;
    puts("P1: start");
    if(send(2,42)||send(2,43)!=-1)return 2;
    n=recv_wait();
    if(n!=43)return 4;
    puts("P1: reply 43");
    if(waitpid(2)!=7)return 6;
    puts("P1: peer exit 7");
    return 0;
}
