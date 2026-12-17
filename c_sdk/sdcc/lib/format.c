#include "stdio.h"
#include <asm/sm83/stdarg.h>
/* One formatting pass; no recursion, floats, long values or width/precision. */
static char *out;
static unsigned int capacity,produced;
static unsigned char console,failed;
static void emit_char(unsigned char c){
    if(produced==32767){failed=1;return;}
    if(console)gb_putc(c);
    else if(capacity && produced<capacity-1)out[produced]=c;
    ++produced;
}
static void decimal(unsigned int n){
    static const unsigned int d[]={10000,1000,100,10,1};
    unsigned char i,digit,seen=0;
    for(i=0;i<5;++i){
        digit=0;while(n>=d[i]){n-=d[i];++digit;}
        if(digit||seen||i==4){emit_char('0'+digit);seen=1;}
    }
}
static void hexadecimal(unsigned int n,unsigned char upper){
    unsigned char i,digit,seen=0;
    for(i=0;i<4;++i){
        digit=(n>>12)&15;
        if(digit||seen||i==3){emit_char(digit<10?'0'+digit:(upper?'A':'a')+digit-10);seen=1;}
        n<<=4;
    }
}
static int format(const char *fmt,va_list ap){
    unsigned int u;int v;const char *s;unsigned char c;
    produced=0;failed=0;
    while(*fmt&&!failed){
        c=*fmt++;
        if(c!='%'){emit_char(c);continue;}
        c=*fmt;if(!c){failed=1;break;}++fmt;
        switch(c){
        case '%':emit_char('%');break;
        case 'c':emit_char((unsigned char)va_arg(ap,int));break;
        case 's':s=va_arg(ap,const char *);if(!s)s="(null)";while(*s&&!failed)emit_char(*s++);break;
        case 'd':case 'i':v=va_arg(ap,int);u=(unsigned int)v;if(v<0){emit_char('-');u=0u-u;}decimal(u);break;
        case 'u':decimal(va_arg(ap,unsigned int));break;
        case 'x':case 'X':hexadecimal(va_arg(ap,unsigned int),c=='X');break;
        default:failed=1;break;
        }
    }
    if(!console&&capacity)out[produced<capacity?produced:capacity-1]=0;
    return failed?-1:(int)produced;
}
int printf(const char *fmt,...){
    int r;va_list ap;va_start(ap,fmt);console=1;r=format(fmt,ap);va_end(ap);return r;
}
int snprintf(char *dst,unsigned int n,const char *fmt,...){
    int r;va_list ap;va_start(ap,fmt);console=0;out=dst;capacity=n;r=format(fmt,ap);va_end(ap);return r;
}
