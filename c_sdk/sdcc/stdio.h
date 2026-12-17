#ifndef GB_SDCC_STDIO_H
#define GB_SDCC_STDIO_H
#include "gbunix.h"
#define EOF (-1)
int putchar(int c);
int getchar(void);
int print(const char *s);
int puts(const char *s);
int print_uint(unsigned int n);
typedef struct { unsigned char fd,active,status; } FILE;
extern FILE gb_stdin,gb_stdout,gb_stderr;
#define stdin (&gb_stdin)
#define stdout (&gb_stdout)
#define stderr (&gb_stderr)
FILE *fopen(const char *,const char *);
int fclose(FILE *);
int feof(FILE *);
int ferror(FILE *);
void clearerr(FILE *);
int fflush(FILE *);
int fgetc(FILE *);
int fputc(int,FILE *);
char *fgets(char *,int,FILE *);
int fputs(const char *,FILE *);
unsigned int fread(void *,unsigned int,unsigned int,FILE *);
unsigned int fwrite(const void *,unsigned int,unsigned int,FILE *);
int printf(const char *,...);
int snprintf(char *,unsigned int,const char *,...);
#endif
