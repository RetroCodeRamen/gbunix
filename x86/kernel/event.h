#ifndef TANUX_EVENT_H
#define TANUX_EVENT_H

#include <stdint.h>

/*
 * input_read (call 60): one input event per frame for the foreground
 * program, as in docs/INPUT.md. MODE 0 is PAD and 1 is POINTER; EVENT is
 * the user address of the 10-byte gb_input_event.
 */
int event_read(uint32_t mode, uint32_t event);

/* The canvas has a new owner: what is held now is not a new press. */
void event_reset(void);

#endif
