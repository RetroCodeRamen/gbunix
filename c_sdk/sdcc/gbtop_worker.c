#include "process.h"
#include <unistd.h>
/* Keep a real descriptor open, and publish a byte heartbeat. */
int main(void){
    int fd=open("/home/sample.txt",O_RDONLY);
    unsigned char beat=0;
    volatile unsigned int work;
    for(;;){
        /* Bounded synthetic workload so hardware time accounting is visible. */
        for(work=0;work<512;++work){}
        send(1,beat++);
        if(sleep_ticks(24+(getpid()&15))<0)break;
    }
    if(fd>=0)close(fd);
    return 0;
}
