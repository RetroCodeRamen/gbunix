/* i386 shim for c_sdk/sdcc/shell_args.h. Reconstructs the GBC raw argument
 * text from argc/argv saved by crt0. Include path places this header
 * ahead of the SDCC original so unchanged echo.c/cat.c can compile. */
#include "gbunix.h"

static char gb_shell_argbuf[GB_START_MAX + 1];

static const char *shell_args(void)
{
    gb_startup_arg(GB_START_ARGS, gb_shell_argbuf);
    return gb_shell_argbuf;
}
