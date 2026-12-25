/* PC-only store report. Packed as /usr/bin/store.
 * Prints the floppy mode in use. mode=live in /etc/store.conf is not
 * built yet: it works as fast, and this program says so. */

#include "stdio.h"
#include "tanux_store.h"

int main(void)
{
    int mode = tanux_store_info(TANUX_STORE_MODE);

    if (mode == TANUX_STORE_MODE_FAST) {
        puts("mode fast");
        return 0;
    }
    if (mode == TANUX_STORE_MODE_LIVE) {
        puts("mode live is not available yet");
        puts("mode fast");
        return 0;
    }
    puts("Store failed");
    return 2;
}
