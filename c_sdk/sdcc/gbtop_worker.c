#include "process.h"
#include <unistd.h>
/* Keep a real descriptor open, and publish a byte heartbeat. */
int main(void){
    int fd=open("/home/sample.txt",O_RDONLY);
    unsigned char beat=0;
    for(;;){
        send(1,beat++);
        if(yield()<0)break;
    }
    if(fd>=0)close(fd);
    return 0;
}
