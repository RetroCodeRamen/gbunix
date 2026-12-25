/* shutdown: make storage safe, then stop (C-026d, C-055b).
 * gb_power(GB_POWER_OFF) writes everything still in RAM to storage and
 * powers the machine off where the edition can. When it returns 0 the
 * machine cannot switch itself off, so shutdown clears the screen, shows
 *     It's now safe to
 *     turn off.
 * at column 0 on rows ROWS/2-1 and ROWS/2 (gb_console_size, C-021), and
 * holds the terminal: it waits on gb_key and ignores every press, so
 * nothing else runs in the foreground until the power is switched off.
 * The message is drawn with the full-screen subset because console output
 * of a running child is only shown when the shell redraws. If shutdown does
 * not own the terminal (a script, a pipeline, a background job) gb_key
 * fails at once, and the message goes to the console instead, exit 0. A
 * refused or failed gb_power prints "Shutdown denied", exit 1. On the Game
 * Boy every completed write is already in battery SRAM and gb_power is the
 * constant 0, so the message appears at once. Portable C (C-002, C-005). */
#include "gbunix.h"

static const char msg[]="It's now safe to\nturn off.\n";

int main(void){
    const char *s;unsigned int row,col=0;
    if(gb_power(GB_POWER_OFF)<0){gb_puts("Shutdown denied\n");return 1;}
    gb_clear();
    row=gb_console_size(GB_CONSOLE_ROWS)/2-1;
    for(s=msg;*s;++s)
        if(*s=='\n'){++row;col=0;}
        else gb_cell(row,col++,(unsigned char)*s);
    gb_refresh();
    while(gb_key()>=0);
    gb_puts(msg);
    return 0;
}
