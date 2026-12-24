#ifndef TANUX_SHELL_H
#define TANUX_SHELL_H

/* Interactive keyboard shell. Does not return.
 * gsh_ran is 1 only when G-Shell actually started this session.
 * The return hint is printed only in that case. */
void shell_run(int gsh_ran);

#endif
