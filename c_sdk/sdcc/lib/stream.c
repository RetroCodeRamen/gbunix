#include "stdio.h"
#include "unistd.h"
static FILE files[4];
FILE gb_stdin={0,1,0},gb_stdout={1,1,0},gb_stderr={2,1,0};
FILE *fopen(const char *path,const char *mode){
    int flags,fd;unsigned char plus=0,bin=0;FILE *f;
    if(*mode=='r') flags=O_RDONLY;
    else if(*mode=='w') flags=O_WRONLY|O_CREAT|O_TRUNC;
    else if(*mode=='a') flags=O_WRONLY|O_CREAT|O_APPEND;
    else return 0;
    ++mode;
    while(*mode){
        if(*mode=='+'&&!plus)plus=1;
        else if(*mode=='b'&&!bin)bin=1;
        else return 0;
        ++mode;
    }
    if(plus)flags=(flags&~3)|O_RDWR;
    fd=open(path,flags);if(fd<3)return 0;
    f=&files[fd-3];f->fd=fd;f->active=1;f->status=0;return f;
}
int fclose(FILE *f){
    if(!f||!f->active||f->fd<3)return EOF;
    if(close(f->fd)<0){f->status|=2;return EOF;}
    f->active=0;return 0;
}
int feof(FILE *f){return f&&f->active&&(f->status&1);}
int ferror(FILE *f){return !f||!f->active||(f->status&2);}
void clearerr(FILE *f){if(f&&f->active)f->status=0;}
int fflush(FILE *f){return (!f||f->active)?0:EOF;}
int fgetc(FILE *f){
    unsigned char c;int n;
    if(!f||!f->active)return EOF;
    if(f->status&1)return EOF;
    n=read(f->fd,&c,1);
    if(n==1)return c;
    f->status|=(n<0?2:1);return EOF;
}
int fputc(int c,FILE *f){
    unsigned char b=c;
    if(!f||!f->active)return EOF;
    if(write(f->fd,&b,1)==1)return b;
    f->status|=2;return EOF;
}
char *fgets(char *s,int n,FILE *f){
    char *p=s;int c;
    if(n<=0||!f||!f->active)return 0;
    while(--n>0){
        c=fgetc(f);if(c==EOF)break;
        *p++=c;if(c==10)break;
    }
    if(p==s&&feof(f))return 0;
    if(p==s&&ferror(f))return 0;
    *p=0;return s;
}
int fputs(const char *s,FILE *f){
    while(*s)if(fputc((unsigned char)*s++,f)==EOF)return EOF;
    return 0;
}
unsigned int fread(void *buf,unsigned int size,unsigned int count,FILE *f){
    unsigned char *p=buf;unsigned int done=0;int n;unsigned int left,chunk;
    if(!size||!count||!f||!f->active||feof(f))return 0;
    while(done<count){
        left=size;
        while(left){
            chunk=left>32767?32767:left;
            n=read(f->fd,p,chunk);
            if(n<0){f->status|=2;return done;}
            if(!n){f->status|=1;return done;}
            p+=n;left-=n;
            if((unsigned int)n<chunk && f->fd!=0){f->status|=1;return done;}
        }
        ++done;
    }
    return done;
}
unsigned int fwrite(const void *buf,unsigned int size,unsigned int count,FILE *f){
    const unsigned char *p=buf;unsigned int done=0,left,chunk;int n;
    if(!size||!count||!f||!f->active)return 0;
    while(done<count){
        left=size;
        while(left){
            chunk=left>32767?32767:left;
            n=write(f->fd,p,chunk);
            if(n<0||(unsigned int)n!=chunk){f->status|=2;return done;}
            p+=n;left-=n;
        }
        ++done;
    }
    return done;
}
