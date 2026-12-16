#include <stdio.h>
int main(void) {
    char line[40];
    puts("Enter text:");
    if(!fgets(line,40,stdin)) { puts("EOF"); return 0; }
    print("You typed: "); print(line); return 0;
}
