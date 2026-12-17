#include "curses.h"
/* A tiny interactive menu, compiled by SDCC, not part of the kernel. */
int main(void) {
    unsigned int choice=0;
    int key;
    initscr();
    for (;;) {
        clear();
        mvaddstr(0,0,"GB/UNIX MENU");
        if (!choice) attron(A_REVERSE);
        mvaddstr(2,1,"Hello");
        attroff(A_REVERSE);
        if (choice) attron(A_REVERSE);
        mvaddstr(4,1,"Exit");
        attroff(A_REVERSE);
        mvaddstr(16,0,"UP/DOWN A:OK B:EXIT");
        refresh();
        key=getch();
        if (key==27) break;
        if (key==KEY_UP || key==KEY_DOWN) choice ^= 1;
        if (key==10) {
            if (choice) break;
            clear();
            mvaddstr(7,2,"Hello, Game Boy!");
            mvaddstr(16,0,"Press a button");
            refresh();
            getch();
        }
    }
    endwin();
    gb_puts("Menu closed.");
    return 0;
}
