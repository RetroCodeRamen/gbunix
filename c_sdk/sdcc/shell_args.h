/* Raw launch argument text through the stable startup contract. Returns a
 * private 38-byte copy, refreshed on every call; it never aliases kernel
 * scratch, so it stays valid across yields and nested spawns. */
#include "gbunix.h"
static char gb_shell_argbuf[38];
static const char *shell_args(void){
    gb_startup_arg(GB_START_ARGS,gb_shell_argbuf);
    return gb_shell_argbuf;
}
