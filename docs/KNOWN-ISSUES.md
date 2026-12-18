# Known issues and limitations

- Ordinary truncate/write is not atomic. Editor preflight prevents common capacity failures, not reset after truncate, concurrent changes during input waits or partial replacement. Durable publication is slice 5.
- File utilities that read until EOF can hang on infinite /dev/zero. Use bounded reads. Non-yielding native code can monopolize the cooperative scheduler.
- Partial reads before chain integrity errors may be interpreted as EOF by SDCC fread. Review error propagation in durability work.
- Stack capacity is 256 bytes; asynchronous IRQ headroom is not exhaustively measured. No isolation. Guards are slice 3.
- Resident ROM has 1,187 free bytes (361 fixed, 826 mapped); 15,886 bytes are free in the reserved service bank. Only bounded non-scheduling leaf services may be relocated under the first banked-service contract. Additional service banks and general nesting are not implemented.
- No runtime init watchdog, shell replacement, scripts, pipes or redirection. Physical validation pending.
