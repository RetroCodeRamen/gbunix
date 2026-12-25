/* The values of c_sdk/sdcc/fcntl.h (C-019). O_TRUNC and O_APPEND are not
   defined, because this runtime's open refuses them: call truncate, or fopen
   with "a". */
#define O_RDONLY 0
#define O_WRONLY 1
#define O_RDWR 2
#define O_CREAT 4
