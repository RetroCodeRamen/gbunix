#ifndef TANUX_SAVE_H
#define TANUX_SAVE_H

/*
 * Fast floppy mode (C-036): the RAM overlay is loaded from the boot floppy
 * at start and written back by the shutdown hook. Disk layout and rules are
 * in x86/docs/OVERLAY.md, "Saving to the floppy".
 */

/* Load the saved files and register the shutdown hook. */
void save_init(void);

/* After a system call: on the first change, set the dirty flag on disk. */
void save_touch(void);

/* Files differ from the last saved copy. */
int save_changed(void);

/* The floppy is in use, so a shutdown must wait. */
int save_busy(void);

#endif
