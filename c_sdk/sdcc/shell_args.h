/* Raw launch argument text through the stable startup contract. Returns a
 * private copy (GB_START_MAX+1 bytes), refreshed on every call; it never
 * aliases kernel scratch: it stays valid across yields and nested spawns. */
#include "gbunix.h"
static char gb_shell_argbuf[GB_START_MAX+1];
static const char *shell_args(void){
    gb_startup_arg(GB_START_ARGS,gb_shell_argbuf);
    return gb_shell_argbuf;
}
