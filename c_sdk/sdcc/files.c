/* Native browser: picker -> preview -> optional explicit native app.
 * Reap preview before launching a child, even inside Desk's group. */
#include "gbui.h"
#include "process.h"
#include "shell_args.h"
#include <unistd.h>
typedef gfx_u8 u8;
static char chosen[38];
/* fileview actions 10..13: Edit, Run, Copy, Paint (path, argument). */
static const char *const paths[]={"/usr/bin/edit",chosen,"/usr/bin/filecopy","/usr/bin/paint"};
static const char *const args[]={chosen,"",chosen,chosen};
static u8 fa,fb,fc;
static int fd;
static unsigned int stamp;
static int launch(const char *path,const char *arg){
    int child=spawn_fg(path,arg);
    return child<0?-1:waitpid(child);
}
/* edit exits 0 after a save and after B+Start cancel, so a save is
 * confirmed only if the file's bytes changed: Fletcher-style pair of 8-bit
 * sums read a byte at a time through the raw gates, at most 255 bytes
 * (edit holds 200; longer files are refused with status 2 anyway). */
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
        if(k>=10&&k<=13){
            h=k-10;
            if(!h)stamp=fingerprint();
            k=launch(paths[h],args[h]);
            /* Successful edit: one status line in the browser, no modal.
             * Any nonzero status rules it out (k kept out of the &&). */
            if(k)h=1;
            if(!h&&fingerprint()!=stamp)gbui_status=" Saved";
        }
        /* edit exits 3 when the save failed: say so, not "Unable to open". */
        if(k)ui_notice(" Files",k==3?" Not saved":" Unable to open");
    }
}
