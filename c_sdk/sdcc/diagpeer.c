#include "process.h"
#include "memory.h"
int main(void){int n=recv_wait();if(n<0||getpid()<2||mem_info(getpid())!=MEM_TASK)return 1;return n+1;}
