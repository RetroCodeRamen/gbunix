#ifndef GB_X86_STDIO_H
#define GB_X86_STDIO_H

#include "gbunix.h"

#define EOF (-1)

/* SDCC FILE layout. Host-C FILE is an opaque int token; unchanged
 * sources treat FILE as a pointer, so this layout is the PC shim. */
typedef struct {
    unsigned char fd, active, status;
} FILE;

extern FILE gb_stdin, gb_stdout, gb_stderr;
#define stdin (&gb_stdin)
#define stdout (&gb_stdout)
#define stderr (&gb_stderr)

int putchar(int c);
int getchar(void);
int print(const char *s);
int puts(const char *s);
int print_uint(unsigned int n);
FILE *fopen(const char *path, const char *mode);
int fclose(FILE *f);
int feof(FILE *f);
int ferror(FILE *f);
void clearerr(FILE *f);
int fflush(FILE *f);
int fgetc(FILE *f);
int fputc(int c, FILE *f);
char *fgets(char *s, int n, FILE *f);
int fputs(const char *s, FILE *f);
unsigned int fread(void *buf, unsigned int size, unsigned int count, FILE *f);
unsigned int fwrite(const void *buf, unsigned int size, unsigned int count,
                    FILE *f);
int printf(const char *fmt, ...);
int snprintf(char *buf, unsigned int size, const char *fmt, ...);

#endif
