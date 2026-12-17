#include <stdio.h>
int main(int argc,char **argv){
    int i;
    print_uint(argc);putchar('\n');
    for(i=0;i<argc;++i)puts(argv[i]);
    return argv[argc]!=0;
}
