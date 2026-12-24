#ifndef GBUNIX_X86_CURSES_H
#define GBUNIX_X86_CURSES_H
/* i386 shim of c_sdk/sdcc/curses.h. Same 20x18 source-level subset.
 * LINES/COLS are Game Boy canvas-mode cells, not the native 80x25 console.
 * Helpers are static inline so unused subset members such as mvaddch
 * do not trip -Wunused-function under -Werror. */
#include "gbunix.h"
#define LINES 18
#define COLS 20
#define OK 0
#define ERR (-1)
#define A_REVERSE 0x100u
#define KEY_UP 0x101
#define KEY_DOWN 0x102
#define KEY_LEFT 0x103
#define KEY_RIGHT 0x104
static unsigned int gbcy, gbcx, gbattr;
static inline int clear(void) {
    gbcy=0; gbcx=0;
    gb_clear(); return OK;
}
static inline int initscr(void) {
    gbattr=0;
    return clear();
}
static inline int move(int y,int x) {
    if ((unsigned int)y>=LINES || (unsigned int)x>=COLS) return ERR;
    gbcy=y; gbcx=x; return OK;
}
static inline int attron(unsigned int attr) {
    if (attr!=A_REVERSE) return ERR;
    gbattr=GB_REVERSE; return OK;
}
static inline int attroff(unsigned int attr) {
    if (attr!=A_REVERSE) return ERR;
    gbattr=0; return OK;
}
static inline int addch(unsigned int ch) {
    unsigned int tile=ch&127u;
    if (gbcx>=COLS || tile<32 || tile>=127 || (ch&~0x17fu)) return ERR;
    if (gb_cell(gbcy,gbcx,tile|gbattr|((ch&A_REVERSE)?GB_REVERSE:0))) return ERR;
    ++gbcx; return OK;
}
static inline int addstr(const char *s) {
    while (*s) {
        if (addch((unsigned char)*s++)==ERR) return ERR;
    }
    return OK;
}
static inline int mvaddch(int y,int x,unsigned int ch) {
    if (move(y,x)==ERR) return ERR;
    return addch(ch);
}
static inline int mvaddstr(int y,int x,const char *s) {
    if (move(y,x)==ERR) return ERR;
    return addstr(s);
}
static inline int refresh(void) {
    gb_refresh(); return OK;
}
static inline int getch(void) {
    int key=gb_key();
    if (key<0) return ERR;
    if (key&GB_B) return 27;
    if (key&GB_A) return 10;
    if (key&GB_UP) return KEY_UP;
    if (key&GB_DOWN) return KEY_DOWN;
    if (key&GB_LEFT) return KEY_LEFT;
    if (key&GB_RIGHT) return KEY_RIGHT;
    if (key&GB_START) return 13;
    if (key&GB_SELECT) return 9;
    return ERR;
}
static inline int endwin(void) {
    gbattr=0; return OK;
}
#endif
