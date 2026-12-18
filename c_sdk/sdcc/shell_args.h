/* Copy these loader arguments before any nested spawn. */
static const char *shell_args(void){
    if(*(unsigned char *)0xc680u && *(unsigned char *)0xc681u>1 && *(unsigned char *)0xc6ebu)
        return (const char *)0xc9b0u;
    return (const char *)0xcc40u;
}
