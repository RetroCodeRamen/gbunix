/* ls [-l] [PATH] (C-053).
 * Default: names in columns across the console, as GNU ls does on a
 * terminal. Columns fill top to bottom, then left to right. A column is as
 * wide as its longest name plus two spaces; the last column on a line gets
 * no padding. The fewest rows win whose lines stay shorter than
 * gb_console_size(GB_CONSOLE_COLS) (20 on the Game Boy), so a line never
 * reaches the last cell and wraps. Directories end in '/' (dir_next). An
 * empty directory prints "(empty)"; a bad path prints "ls failed", status 2
 * (the old G-Shell built-in strings).
 * -l, or output redirected to a file (stream_output_fd() >= 0): one name per
 * line and nothing else, the bytes ls always wrote. A pipe cannot be told
 * from the console, so pipelines and scripts that parse names use ls -l.
 * More than LS_MAX names also prints one per line. Names keep directory
 * order (no sorting). Each name is read again by its ID when printed, so
 * only IDs and lengths are kept. Portable C: no int width assumed (C-005). */
#include <unistd.h>
#include <stdio.h>
#include "gbunix.h"
#include "streams.h"
#include "shell_args.h"
#define LS_MAX 128
static char entry[13];
static int ids[LS_MAX];
static unsigned char len[LS_MAX],wid[LS_MAX];
static unsigned int n,rows,w;
/* Column widths for this row count; 0 when a line would be >= w cells. */
static unsigned char fits(void){
    unsigned int c,i=0,e,t=0;unsigned char m;
    for(c=0;i<n;++c){
        m=0;
        for(e=i+rows;i<n && i<e;++i)if(len[i]>m)m=len[i];
        wid[c]=m+2;t+=m+2;
        if(t>w+1)return 0;
    }
    return 1;
}
int main(void){
    const char *s=shell_args();
    int dir,k=0;unsigned char l=0,m;unsigned int r,c,i;
    if(s[0]=='-' && s[1]=='l' && (s[2]==' ' || !s[2])){l=1;s+=2;while(*s==' ')++s;}
    if(stream_output_fd()>=0)l=1;
    dir=gb_raw_resolve(*s?s:".");
    if(dir>=0 && !l)
        while((k=dir_next(dir,k,entry))>=0){
            if(n==LS_MAX){l=1;break;}
            for(m=0;entry[m];++m);
            ids[n]=k;len[n++]=m;++k;
        }
    if(l){
        if(dir<0)return 2;
        k=0;
        while((k=dir_next(dir,k,entry))>=0){puts(entry);++k;}
        return k==-1?0:2;
    }
    if(dir<0 || k!=-1){puts("ls failed");return 2;}
    if(!n){puts("(empty)");return 0;}
    w=gb_console_size(GB_CONSOLE_COLS);
    for(rows=1;rows<n && !fits();++rows);
    for(r=0;r<rows;++r){
        for(c=0,i=r;i<n;i+=rows,++c){
            dir_next(dir,ids[i],entry);gb_puts(entry);
            if(i+rows<n)for(m=len[i];m<wid[c];++m)gb_putc(' ');
        }
        gb_putc(10);
    }
    return 0;
}
