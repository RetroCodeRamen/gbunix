#ifndef GB_SDCC_STDIO_H
#define GB_SDCC_STDIO_H
#include "gbunix.h"
#define EOF (-1)
static int putchar(int c){gb_putc((unsigned char)c);return (unsigned char)c;}
static int getchar(void){return gb_getchar();}
static int print(const char *s){gb_puts(s);return 0;}
static int puts(const char *s){gb_puts(s);gb_putc(10);return 0;}
static int print_uint(unsigned int n){
    static const unsigned int divisors[]={10000,1000,100,10,1};
    unsigned int i;unsigned char digit,started=0;
    for(i=0;i<5;++i){
        digit=0;while(n>=divisors[i]){n-=divisors[i];++digit;}
        if(digit || started || i==4){gb_putc('0'+digit);started=1;}
    }
    return 0;
}
#endif
