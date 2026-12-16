#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
int main(void) {
    int fd = open("sample.txt", 0);
    char buf[5];
    if (fd == -1) return 1;
    if (read(fd, buf, 5) != 5) return 2;
    close(fd);
    if (buf[0] != 'a') return 3;
    puts("C bank 3 read OK");
    return 41;
}
