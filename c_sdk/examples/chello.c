#include <stdio.h>
int main(int argc,char **argv) {
    int i=1;
    puts("Hello from C!");
    while(i<argc) { puts(argv[i]); i++; }
    return 0;
}
