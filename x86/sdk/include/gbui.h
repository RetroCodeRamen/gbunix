#ifndef GBUNIX_X86_GBUI_H
#define GBUNIX_X86_GBUI_H
#include "ui.h"

#define GBUI_VERSION 1
#define GBUI_OK 0
#define GBUI_CANCEL 1
#define GBUI_ERROR (-1)

int gbui_window(const char *title);
int gbui_dialog(const char *title, const char *message, const char *accept,
                const char *cancel);
int gbui_prompt(const char *title, char *out, gfx_u8 max);

#endif
