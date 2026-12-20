#include "process.h"
#include "memory.h"
int main(void){int n=recv_wait();if(n<0||getpid()<2||mem_info(proc_info(getpid(),PROC_BANK))!=MEM_TASK)return 1;return n+1;}
