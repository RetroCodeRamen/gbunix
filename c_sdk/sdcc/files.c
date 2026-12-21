/* Native browser: picker -> preview -> optional explicit native app.
 * Reap preview before launching a child, even inside Desk's group. */
#include "gbui.h"
#include "process.h"
#include "shell_args.h"
#include <string.h>
typedef gfx_u8 u8;
static char chosen[38];
static const char *const handlers[]={ "/usr/bin/edit",0,"/usr/bin/filecopy","/usr/bin/paint" };
static int launch(const char *path,const char *args){
    int child=spawn_fg(path,args);
    return child<0?-1:waitpid(child);
}
int main(void){
    const char *arg=shell_args();
    int k;
    if(!*arg)arg="/home";
    for(;;){
        k=gbui_browse(arg,chosen);
        arg=0;
        /* Dispatch only enumerated success actions. Explicit branches also
         * avoid an observed SDCC 16-bit combined-condition register reuse. */
        if(k==0)k=launch("/usr/bin/fileview",chosen);
        else if(k==GBUI_MANAGE)k=launch("/usr/bin/fileops",chosen);
        else return k==GBUI_CANCEL?0:2;
        if(k>=10&&k<=13)k=k==11?launch(chosen,""):launch(handlers[k-10],chosen);
        /* edit exits 3 when the save failed: say so, not "Unable to open". */
        if(k==3)ui_notice(" Files"," Not saved");
        else if(k)ui_notice(" Files"," Unable to open");
    }
}
