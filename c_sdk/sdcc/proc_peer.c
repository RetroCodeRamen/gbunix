#include <stdio.h>
#include "process.h"
int main(void){
    int n;
    if(getpid()!=2)return 1;
    puts("P2: start");
    n=recv();if(n!=42)return 2;
    if(send(1,n+1))return 3;
    if(yield())return 4;
    puts("P2: exit");
    return 7;
}
