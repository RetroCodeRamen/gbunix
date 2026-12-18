# Known issues and limitations

- Ordinary truncate/write is not atomic. Editor preflight prevents common capacity failures, not reset after truncate, concurrent changes during input waits or partial replacement. Durable publication is slice 5.
- File utilities that read until EOF can hang on infinite /dev/zero. Use bounded reads. Non-yielding code can monopolize the scheduler. A+B+Select+Start can abandon a session during sampled native execution. A disabled timer, a kernel hang or a stuck bank-7 hook can still require reset. See [recovery limits](SCHEDULER.md).
- Deadlock detection requires no runnable or sleeping task. It cannot diagnose livelock or cycles masked by an unrelated active peer. Slots retire after generation 32767 for the session. Collect all dynamic children with waitpid, even after a kill.
- Partial reads before chain integrity errors may be interpreted as EOF by SDCC fread. Review error propagation in durability work.
- Stack checks sample execution. A native write can miss the guard, the byte checksum can collide, and an IRQ may arrive after damage has occurred. No hardware isolation. See [stack limitations](STACK-SAFETY.md).
- Resident ROM has 303 free bytes (123 fixed, 180 mapped); 15,886 bytes are free in the reserved service bank. Only bounded non-scheduling leaf services may be relocated under the first banked-service contract. Additional service banks and general nesting are not implemented.
- No runtime init watchdog, shell replacement, scripts, pipes or redirection. Physical validation pending.
