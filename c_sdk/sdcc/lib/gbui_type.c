#include "gbui.h"
/* Keyboard first (contract C-042): one typed character into the text area.
 * Its own module, so programs that never call it (every Game Boy build
 * today, where gb_key_char() is the constant -1) do not link it. */
int gbui_text_type(int ch){
    if(ch==GB_KEY_BACKSPACE)return gbui_text_backspace();
    if(ch==GB_KEY_ENTER)ch='\n';
    else if((unsigned int)(ch-32)>94)return -1;
    return gbui_text_insert(ch);
}
