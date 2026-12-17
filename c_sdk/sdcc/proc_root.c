#include <stdio.h>
#include "process.h"
int main(void){
    int n;
    if(getpid()!=1)return 1;
    puts("P1: start");
    if(send(2,42)||send(2,43)!=-1)return 2;
    if(yield())return 3;
    n=recv();
    if(n!=43)return 4;
    puts("P1: reply 43");
    while(peer_status()<0)if(yield())return 5;
    if(peer_status()!=7)return 6;
    puts("P1: peer exit 7");
    return 0;
}
