#ifndef GB_STDIO_H
#define GB_STDIO_H
#define EOF (-1)
#define FILE int
#define stdin ((FILE *)1)
#define stdout ((FILE *)2)
#define stderr ((FILE *)3)
int putchar(int c);
int puts(const char *s);
int print(const char *s);
int print_uint(unsigned int n);
FILE *fopen(const char *path,const char *mode);
int fclose(FILE *f);
int fgetc(FILE *f);
int getchar(void);
int fputc(int c,FILE *f);
int fputs(const char *s,FILE *f);
char *fgets(char *s,int n,FILE *f);
int feof(FILE *f);
int ferror(FILE *f);
void clearerr(FILE *f);
unsigned int fread(char *s,unsigned int size,unsigned int count,FILE *f);
unsigned int fwrite(const char *s,unsigned int size,unsigned int count,FILE *f);
/* Literal formats only in the experimental compiler. */
int printf(const char *fmt,...);
int sprintf(char *dest,const char *fmt,...);
int snprintf(char *dest,unsigned int cap,const char *fmt,...);
#endif
