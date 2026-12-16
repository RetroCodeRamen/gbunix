#ifndef GB_BANK_H
#define GB_BANK_H
/* Returns byte status 0..255, or -1 on invalid/unloaded bank. */
int far_call(unsigned int bank);
#endif
