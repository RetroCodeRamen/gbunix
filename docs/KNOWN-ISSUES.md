# Known issues and limitations

- [Atomic replacement](DURABILITY.md) covers up to 224 bytes and the 200-byte editor. Ordinary truncate/write, append, rename, unlink and multi-call creation remain vulnerable to interrupted changes. Save recovery assumes byte writes complete in order. Keep backups and use the matching ROM to replay pending journals.
- File utilities that read until EOF can hang on infinite /dev/zero. Use bounded reads. Non-yielding code can monopolize the scheduler. A+B+Select+Start can abandon a session during sampled native execution. A disabled timer, a kernel hang or a stuck bank-7 hook can still require reset. See [recovery limits](SCHEDULER.md).
- Deadlock detection requires no runnable or sleeping task. It cannot diagnose livelock or cycles masked by an unrelated active peer. Slots retire after generation 32767 for the session. Collect all dynamic children with waitpid, even after a kill.
- Partial reads before chain integrity errors may be interpreted as EOF by SDCC fread. Review error propagation in durability work.
- Stack checks sample execution. A native write can miss the guard, the byte checksum can collide, and an IRQ may arrive after damage has occurred. No hardware isolation. See [stack limitations](STACK-SAFETY.md).
- Resident ROM has 4,501 free bytes (1,503 fixed, 2,998 mapped). Another 12,858 bytes are free in the reserved service bank. Only bounded non-scheduling leaf services may be relocated under the first banked-service contract. Additional service banks and general nesting are not implemented.
- The historical /lib/abi text still says 82 entries. Use the compiled [ABI reference](ABI.md) for all 85. The compact directory preserves existing base text for cover fingerprints except for /boot/version, which changes each release.
- [Restart](INIT.md) ends all jobs before validating the next executable. There is no session rollback, automatic crash retry, heartbeat watchdog or package rollback. Manual recovery launches cannot request an init handoff. Old SRAM copies of G-Shell and GBTop may shadow the updated programs.
- Scripts, pipes and redirection remain planned. Physical validation pending.
