/* Included once by the SDK-generated startup translation unit. */
#include "gbunix.h"
/* Static, inside the cleared arena: the only gb_startup_arg failures are a
 * bad selector or buffer, so both copies always succeed here. */
static char gb_cmdname[GB_START_MAX+1],gb_argtext[GB_START_MAX+1];
static char *gb_argv[GB_ARG_MAX+1];
int main(void) {
    unsigned int n=1;
    char *p=gb_argtext;
    gb_startup_arg(GB_START_NAME,gb_cmdname);
    gb_startup_arg(GB_START_ARGS,gb_argtext);
    gb_argv[0]=gb_cmdname;
    while(*p && n<GB_ARG_MAX) {
        while(*p==' ') ++p;
        if(!*p) break;
        gb_argv[n++]=p;
        while(*p && *p!=' ') ++p;
        if(*p) *p++=0;
    }
    gb_argv[n]=0;
    return gb_user_main(n,gb_argv);
}
