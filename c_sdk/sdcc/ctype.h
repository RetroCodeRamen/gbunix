#ifndef GB_SDCC_CTYPE_H
#define GB_SDCC_CTYPE_H
static int isspace(int c){return c==' '||(c>=9&&c<=13);}
static int isdigit(int c){return c>='0'&&c<='9';}
static int isalpha(int c){return (c>='A'&&c<='Z')||(c>='a'&&c<='z');}
#endif
