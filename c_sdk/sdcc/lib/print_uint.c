#include "stdio.h"
int print_uint(unsigned int n){
    static const unsigned int divisors[]={10000,1000,100,10,1};
    unsigned int i;unsigned char digit,started=0;
    for(i=0;i<5;++i){
        digit=0;while(n>=divisors[i]){n-=divisors[i];++digit;}
        if(digit || started || i==4){gb_putc('0'+digit);started=1;}
    }
    return 0;
}
