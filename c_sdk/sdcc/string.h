#ifndef GB_SDCC_STRING_H
#define GB_SDCC_STRING_H
typedef unsigned int size_t;
size_t strlen(const char *s);
char *strcpy(char *dst,const char *src);
int strcmp(const char *a,const char *b);
void *memcpy(void *dst,const void *src,size_t n);
void *memset(void *dst,int c,size_t n);
int memcmp(const void *,const void *,size_t);
#endif
