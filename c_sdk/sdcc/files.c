/* Native browser: picker -> preview -> optional explicit native app.
 * Reap preview before launching a child, even inside Desk's group. */
#include "gbui.h"
#include "process.h"
#include "shell_args.h"
#include <unistd.h>
typedef gfx_u8 u8;
static char chosen[GB_PATH_MAX+1];
/* fileview actions 10..14: Edit, Run, Copy, Paint, Notes (path, argument). */
static const char *const paths[]={"/usr/bin/edit",chosen,"/usr/bin/filecopy","/usr/bin/paint","/usr/bin/notes"};
static const char *const args[]={chosen,"",chosen,chosen,chosen};
static u8 fa,fb,fc;
static int fd;
static unsigned int stamp;
static int launch(const char *path,const char *arg){
    int child=spawn_fg(path,arg);
    return child<0?-1:waitpid(child);
}
/* Edit, Paint and Notes exit 0 after a save and after a cancel, quit or
 * unchanged close, so a save is confirmed only if the file's bytes
 * changed: Fletcher-style pair of 8-bit sums read a byte at a time through
 * the raw gates, at most 255 bytes (edit and notes hold 200, refusing
 * longer files with status 2; GBP1 art is 68). */
static unsigned int fingerprint(void){
    u8 n=0;
    fa=fb=0;
    if((fd=gb_raw_open(chosen))>=0){
        while(--n&&gb_raw_read(fd,&fc,1)==1){fa+=fc;fb+=fa;}
        gb_raw_close(fd);
    }
    return fb<<8|fa;
}
int main(void){
    const char *arg=shell_args();
    int k;
    u8 h;
    if(!*arg)arg="/home";
    for(;;){
        k=gbui_browse(arg,chosen);
        arg=0;
        /* Dispatch only enumerated success actions. Explicit branches also
         * avoid an observed SDCC 16-bit combined-condition register reuse. */
        if(k==0)k=launch("/usr/bin/fileview",chosen);
        else if(k==GBUI_MANAGE)k=launch("/usr/bin/fileops",chosen);
        else return k==GBUI_CANCEL?0:2;
        /* 10..14 in one unsigned compare; -1 and signals fall outside. */
        if((unsigned int)(k-10)<5){
            h=k-10;
            /* Stamp every action: Copy never writes chosen, so it stays
             * silent; Run (h=1) is excluded below. */
            stamp=fingerprint();
            k=launch(paths[h],args[h]);
            /* Successful Edit or Paint save: one status line in the
             * browser, no modal. Any nonzero status rules it out (k kept
             * out of the &&). */
            if(k)h=1;
            if(h!=1&&fingerprint()!=stamp)gbui_status=" Saved";
        }
        /* edit exits 3 when the save failed, notes when it closed with
         * changes not saved: say so, not "Unable to open". Paint exits 0
         * (quit) or 2 (refused), never 3. */
        if(k)ui_notice(" Files",k==3?" Not saved":" Unable to open");
    }
}
