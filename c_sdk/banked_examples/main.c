#include <stdio.h>
#include <gbbank.h>
int main(int argc, char **argv) {
    if (argc > 1) puts(argv[1]);
    if (far_call(2) != 42) return 1;
    if (far_call(4) != -1) return 2;
    if (far_call(258) != -1) return 3;
    puts("C bank 1 restored");
    return 0;
}
