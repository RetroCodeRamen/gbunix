#include <stdio.h>
int main(void) {
    char buf[12]; int n;
    n=snprintf(buf,12,"%s:%d","Value",-32768);
    if(n!=12) return 1;
    puts(buf);
    printf("%u %x %X %% %c\n",65535,48879,48879,'!');
    return 0;
}
