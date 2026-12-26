/* reboot: restart the system (C-026, C-055).
 * Where GB_REBOOT_CONFIRM is 1 (the Game Boy) the word yes is required:
 * anything else prints "Type reboot yes" and exits 2. Where it is 0 (the PC)
 * plain reboot is enough and arguments are ignored, so "reboot yes" works on
 * both. gb_power(GB_POWER_REBOOT) writes storage
 * and resets the machine where the edition can; on the Game Boy it is the
 * constant 0, so reboot asks init for a supervised restart instead, as
 * G-Shell's restart does: init ends the whole session, background jobs
 * included, rereads /etc/init.conf and launches the configured shell. Init
 * accepts this only from a direct foreground child of the init-started
 * shell while that shell waits for it; otherwise (a manual gsh, a script or
 * pipeline, a refused or failed gb_power) reboot prints "Reboot denied" and
 * exits 1. Portable C (C-002, C-005). */
#include <string.h>
#include "gbunix.h"
#include "shell_args.h"

int main(void){
    if(GB_REBOOT_CONFIRM&&strcmp(shell_args(),"yes")){gb_puts("Type reboot yes\n");return 2;}
    if(gb_power(GB_POWER_REBOOT)>=0)gb_init_switch(INIT_RESTART,0);
    gb_puts("Reboot denied\n");
    return 1;
}
