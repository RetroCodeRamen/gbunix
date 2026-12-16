#include <stdio.h>
#include <gbbank.h>
int main(void) {
    puts("C bank 2");
    if (far_call(3) != 41) return 2;
    puts("C bank 2 restored");
    return 42;
}
