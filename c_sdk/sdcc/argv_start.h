/* Included once by the SDK-generated startup translation unit. */
static char gb_cmdname[38],gb_argtext[38];
static char *gb_argv[21];
int main(void) {
    unsigned int i,n=1;
    const char *name=(const char *)0xc020u;
    const char *args=(const char *)0xcc40u;
    char *p=gb_argtext;
    if (*(const unsigned char *)0xc680u && *(const unsigned char *)0xc681u>1 && *(const unsigned char *)0xc6ebu) {
        name=(const char *)0xc6a8u;args=(const char *)0xc9b0u;
    }
    for(i=0;i<37 && name[i];++i) gb_cmdname[i]=name[i];
    gb_cmdname[i]=0;
    for(i=0;i<37 && args[i];++i) gb_argtext[i]=args[i];
    gb_argtext[i]=0;
    gb_argv[0]=gb_cmdname;
    while(*p && n<20) {
        while(*p==' ') ++p;
        if(!*p) break;
        gb_argv[n++]=p;
        while(*p && *p!=' ') ++p;
        if(*p) *p++=0;
    }
    gb_argv[n]=0;
    return gb_user_main(n,gb_argv);
}
