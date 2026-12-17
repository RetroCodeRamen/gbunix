#include "string.h"
int memcmp(const void *a,const void *b,size_t n){
 const unsigned char *p=a,*q=b;
 while(n--){if(*p!=*q)return (int)*p-(int)*q;++p;++q;}return 0;
}
