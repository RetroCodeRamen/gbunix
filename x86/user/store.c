/* PC-only store report. Packed as /usr/bin/store.
 * Prints the floppy mode applied from /etc/store.conf. */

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
        puts("mode live");
        return 0;
    }
    puts("Store failed");
    return 2;
}
