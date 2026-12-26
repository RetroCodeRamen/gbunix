#ifndef TANUX_USER_CTX_H
#define TANUX_USER_CTX_H

#include <stdint.h>

/*
 * P2d/P2e/P2f/P3b: one bounded disposable user context, one kernel-internal
 * process identity, and one per-identity descriptor table. Owns exactly
 * two PMM pages (code + stack), validates entry/stack ranges, and frees
 * those pages immediately on explicit exit or ring-3 fault. Identity
 * (PID, generation, parent, state, exit status) is retained until kernel
 * collect. Descriptors belong to the identity generation and are closed
 * before the identity becomes a zombie. P2f diagnostic I/O stays on the
 * armed 0x30 gate. P3b public calls use int 0x80 and the same table,
 * grown to 8 BSS slots so ramdisk files can occupy fds 3–7. P3e keeps
 * those diagnostics on one identity and adds a process table (USER_PROC_SLOTS)
 * for loaded programs, spawn, and wait.
 */

#define USER_CTX_OK           0
#define USER_CTX_EXIT         0
#define USER_CTX_FAULT        1
#define USER_CTX_ERR         -1

#define USER_IDENT_PID_KERNEL 1u
#define USER_IDENT_PID_USER   2u

#define USER_IDENT_READY      1
#define USER_IDENT_RUNNING    2
#define USER_IDENT_EXITED     3
#define USER_IDENT_FAULTED    4
#define USER_IDENT_SLEEPING   5
#define USER_IDENT_WAITING    6
#define USER_IDENT_BLOCKED    7 /* on an empty or full pipe */

#define USER_IDENT_STATUS_OK    0
#define USER_IDENT_STATUS_FAULT 255 /* internal fault status, not a public signal */
#define USER_IDENT_STATUS_KILL  143 /* proc_kill / proc_kill_gen, matching GBC */

#define USER_SIG_INVALID (-1)
#define USER_SIG_NOPROC  (-2)
#define USER_SIG_DENIED  (-3)
#define USER_SIG_EXITED  (-4)
#define USER_SIGINT      2
#define USER_SIGKILL     9
#define USER_SIGTERM     15
#define USER_SIGF_INT    1
#define USER_SIGF_TERM   2
#define USER_SIG_CATCH   0x40
#define USER_SIG_PENDING 0x41

#define USER_FD_SLOTS         8u
#define USER_FD_CLOSED        0
#define USER_FD_STDIN         1 /* console read */
#define USER_FD_STDOUT        2 /* console write */
#define USER_FD_STDERR        3 /* console write */
#define USER_FD_FILE          4 /* ramdisk or overlay file */
#define USER_FD_OVFILE        5 /* overlay slot in file_index */
#define USER_FD_PIPE          6 /* either end; pipe.c knows whose is which */
#define USER_FD_TOKEN_MAX     0xFFFFu

/* P3c loaded image: 64 KiB payload+BSS plus a 16 KiB stack. */
#define USER_CTX_LOAD_PAGES   20u

/*
 * Internal diagnostic op for a ring-3 stdout token write on the armed
 * 0x30 gate. Not a public syscall ID or stable numbering contract.
 * EAX=op, EBX=fd, ECX=bounded integer token; no pointer arguments.
 */
#define USER_DIAG_OP_FD_WRITE 2u

int user_ctx_create(void);

/*
 * Bind an already mapped i386 image. Pages are owned by the context after
 * success and are freed on exit, fault, or cleanup. Stamps the P2e identity.
 */
int user_ctx_bind_loaded(const uint32_t *virt, const uint32_t *phys, unsigned n,
                         uint32_t image_base, uint32_t image_bytes,
                         uint32_t stack_base, uint32_t stack_bytes);

int user_ctx_alive(void);
int user_ctx_running(void);

uint32_t user_ctx_code_page(void);
uint32_t user_ctx_stack_page(void);

/* Reject addresses outside the owned code/stack pages. */
int user_ctx_set_entry(uint32_t eip);
int user_ctx_set_stack(uint32_t esp);

/*
 * Enter ring 3 at the validated entry/stack. Returns USER_CTX_EXIT after
 * explicit diagnostic exit, USER_CTX_FAULT after a recovered ring-3 fault,
 * or USER_CTX_ERR on setup/validation failure. On exit or fault the two
 * user pages are freed and every descriptor is closed before return;
 * identity remains until collect.
 */
int user_ctx_run(void);

/*
 * Same lifecycle as user_ctx_run, but the ring-3 stub uses the public
 * int 0x80 gate. Vector 0x30 stays diagnostic-only and is not armed.
 */
int user_ctx_run_public(void);

/* Revoke/free any remaining owned pages. Does not collect identity. Idempotent. */
int user_ctx_cleanup(void);

/* Validate [ptr, ptr+len) against the calling context's owned user pages. */
int user_ctx_owned_range(uint32_t ptr, uint32_t len);
int user_ctx_copy_from_user(uint32_t ptr, void *dst, uint32_t len);
int user_ctx_copy_to_user(uint32_t ptr, const void *src, uint32_t len);

/* Kernel-internal identity. Queryable while held, including unreaped zombies. */
int user_ident_held(void);
uint32_t user_ident_pid(void);
uint32_t user_ident_parent(void);
uint32_t user_ident_generation(void);
int user_ident_state(void);
/* True for the USER_IDENT_ states of a process that has not ended. */
int user_ident_live_state(int state);
int user_ident_exit_status(void);

/*
 * Collect only matching PID+generation of an exited or faulted identity.
 * Rejects a missing identity, a stale generation, and a still-live context.
 */
int user_ident_collect(uint32_t pid, uint32_t generation);

/* P3e process table: at most 5 held user identities, BSS only. G-Shell,
 * Desk, Files, Notes and notesmenu run at the same time (P4f2). */
#define USER_PROC_SLOTS 5u
/* Per-slot ring-0 trap stack used as TSS ESP0 while that identity runs. */
#define USER_PROC_KSTACK_BYTES 4096u
/* P3h: at most 38 CWD bytes per slot, 190 static BSS bytes total. */
#define USER_CWD_BYTES 38u
/* P3i: packed launch basename, at most 15 characters plus NUL. */
#define USER_NAME_BYTES 16u

int user_proc_live_count(void);
int user_proc_held_count(void);
uint32_t user_proc_current_pid(void);

/* Live CWD of the running identity. PID 1 and a missing slot use "/". */
const char *user_cwd(void);
int user_cwd_set(const char *path);
/* True when any held identity CWD is CANON or a descendant of CANON. */
int user_cwd_any_under(const char *canon);
/* Rewrite held CWDs after a same-parent directory rename. */
int user_cwd_rewrite(const char *old_canon, const char *new_canon);
int user_cwd_rewrite_fits(const char *old_canon, const char *new_canon);

/*
 * Bind a loaded image as a child of parent_pid. Maps stay installed.
 * parent_pid 1 is the kernel session.
 */
int user_ctx_bind_child(const uint32_t *virt, const uint32_t *phys, unsigned n,
                        uint32_t image_base, uint32_t image_bytes,
                        uint32_t stack_base, uint32_t stack_bytes,
                        uint32_t parent_pid);

/* Unmap current user VAs without freeing physical pages. */
int user_ctx_unmap_keep(void);
/* Remap a kept loaded image at the fixed user VAs. */
int user_ctx_remap_keep(void);

/* Save/restore the current working set into its table slot. */
int user_ctx_save_current(void);
int user_ctx_load_pid(uint32_t pid);
int user_ctx_detach_current(void);
int user_ctx_attach_pid(uint32_t pid);

/* Drop unreaped children of pid: free live READY/RUNNING/SLEEPING/WAITING
 * pages, collect zombies. */

void user_proc_reap_children(uint32_t pid);

int user_proc_child_state(uint32_t parent_pid, uint32_t child_pid);
int user_proc_child_status(uint32_t parent_pid, uint32_t child_pid);
uint32_t user_proc_child_generation(uint32_t parent_pid, uint32_t child_pid);

/* P3f: enumerate held identities and query/kill by PID+generation. */
int user_proc_next_held(uint32_t after);
int user_proc_held_info(uint32_t pid, uint32_t *parent_out, uint32_t *gen_out,
                        int *state_out, int *status_out);
int user_proc_kill_gen(uint32_t caller, uint32_t pid, uint32_t generation);
int user_proc_can_kill(uint32_t caller, uint32_t pid);
int user_proc_signal(uint32_t caller, uint32_t pid, uint32_t generation,
                     uint32_t sig);
int user_proc_signals(uint32_t pid);
int user_proc_set_name(const char *name);
int user_proc_namechar(uint32_t pid, uint32_t index);
int user_proc_snapshot(uint32_t pid, uint32_t *parent_out, uint32_t *gen_out,
                       int *state_out, char *name_out, unsigned name_cap);
uint32_t user_proc_epoch(void);

/* Scheduler accessors. Slot fields survive unmap/remap. */
int user_ctx_is_loaded(void);
int user_proc_cur_index(void);
int user_proc_held_at(int idx);
uint32_t user_proc_pid_at(int idx);
int user_proc_state_at(int idx);
int user_proc_staged_at(int idx);
int user_proc_staged_pid(uint32_t pid);
void user_proc_set_staged_pid(uint32_t pid, int staged);
uint32_t user_proc_kstack_top_index(int idx);
uint32_t *user_proc_kern_esp_ptr(int idx);
uint32_t user_proc_kern_esp_at(int idx);
void user_proc_set_kern_esp(int idx, uint32_t esp);
int user_proc_started_at(int idx);
void user_proc_set_started(int idx, int started);
void user_proc_set_wake(int idx, uint32_t tick);
uint32_t user_proc_wake_at(int idx);
void user_proc_set_waitpid(int idx, uint32_t pid);
uint32_t user_proc_waitpid_at(int idx);
void user_proc_wake_slot(int idx);
/* Make PID ready if it is blocked on the pipe. PID 0 is ignored. */
void user_proc_unblock(uint32_t pid);
int user_proc_any_waiting(void);
void user_ctx_mark_running(void);
void user_ctx_mark_ready(void);
void user_ctx_mark_ready_keep_ident(void);
void user_ctx_set_ident_state(int state);
int user_ctx_activate_pid(uint32_t pid);
uint32_t user_sched_entry(void);
uint32_t user_sched_esp(void);
int user_ctx_exit_result(void);
int user_ctx_sched_begin(void);

/* Descriptor table is owned by PID+generation, not by a page address. */
int user_fd_open_count(void);
uint32_t user_fd_owner_pid(void);
uint32_t user_fd_owner_generation(void);
int user_fd_kind(unsigned fd);

/*
 * Kernel-internal console I/O against the live identity. Write emits one
 * bounded integer token on VGA and serial. Stdin read while live returns
 * 0 (EOF). Invalid fd, wrong direction, zombie, and missing identity fail
 * and emit nothing. Blocking keyboard input is out of scope.
 */
int user_fd_write(int fd, uint32_t token);
int user_fd_read(int fd);

/* Public ABI helpers against the live identity table. */
int user_fd_open_file(uint32_t file_index, uint32_t size);
int user_fd_open_ov(uint32_t slot, uint32_t size, int writable);
int user_fd_close(int fd);
int user_fd_file_info(int fd, uint32_t *index_out, uint32_t *offset_out,
                      uint32_t *size_out);
int user_fd_file_advance(int fd, uint32_t n);
int user_fd_file_writable(int fd);
int user_fd_file_set_offset(int fd, uint32_t offset);
int user_fd_file_set_size(int fd, uint32_t size);
int user_fd_is_overlay(int fd);
int user_fd_ov_slot_busy(int slot);
/* Commit `writer | child` (writer 0: child alone) with the caller's `<` and
 * `>` descriptors, then let the staged children run. */
int user_fd_bind(uint32_t writer, uint32_t child_pid, int in_fd, int out_fd);
int user_fd_stream_out(void);
/* Keep child fd 1 and borrowed fd 3 on the same overlay offset. */
void user_fd_sync_redirect_pair(int fd);

/* Armed handlers. Trap returning 0 resumes ring 3; exit/fault do not return. */
int user_ctx_on_trap(void);
int user_ctx_on_syscall(void);
int user_ctx_on_fault(uint32_t vector, uint32_t error);

/*
 * Boot demo: P2d ownership/isolation/fault/cleanup plus P2e identity
 * lifecycle and P2f console descriptor table (PID 2 owns fds 0/1/2,
 * live stdout token, invalid fd/direction reject, ring-3 stdout write,
 * close on exit/fault before collect, fresh table on later generation).
 */
int user_ctx_demo_run(void);

#endif
