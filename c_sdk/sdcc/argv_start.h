/* Included once by the SDK-generated startup translation unit. */
#include "gbunix.h"
/* Static, inside the cleared arena: the only gb_startup_arg failures are a
 * bad selector or buffer, so both copies always succeed here. */
static char gb_cmdname[38],gb_argtext[38];
static char *gb_argv[21];
int main(void) {
    unsigned int n=1;
    char *p=gb_argtext;
    gb_startup_arg(GB_START_NAME,gb_cmdname);
    gb_startup_arg(GB_START_ARGS,gb_argtext);
    gb_argv[0]=gb_cmdname;
    while(*p && n<20) {
        while(*p==' ') ++p;
        if(!*p) break;
        gb_argv[n++]=p;
        while(*p && *p!=' ') ++p;
        if(*p) *p++=0;
    }
    gb_argv[n]=0;
    return gb_user_main(n,gb_argv);
}
