# G-Shell scripting and streams

The [0.6.5.9 guide](STREAMS.md) covers syntax, safety and native implementation. See [measurements](STREAM-RESULTS.md) for the cost of each workload. Earlier design sketches are in Git history.

The first release spends one slot on an independent command runner. This leaves room for two stages on the current four-slot scheduler. One 64-byte ring provides backpressure without an SRAM spool. Extended language features such as quoting, conditionals, variables and loops remain future work. Use sh FILE for line-oriented scripts. The recovery shell retains its own run command.

## Mandatory physical gate before 0.7

Use backed-up or expendable saves. Record console revision, flashcart model, active SRAM geometry and ROM hash. Test cold boot, power cycling after a completed write, recovery chords, shell replacement, history and scrollback. Check sh demo.sh on the standard demo image, then test echo hello | wc, file redirection, early reader close, GBTop supervision, workspace reclamation and repeated reads and writes on each supported profile. Reopen the save after power cycling and compare its contents. Record mapper and display behavior, then resolve material failures before graphics. Leave flashcart firmware unchanged.

## Next language improvements (planned)

After the [namespace and kernel consolidation](DESIGN-DIRECTION.md), use bounded explicit PATH lookup (/usr/local/bin before /usr/bin), quoting, environment/variables, exit status expansion ($?) and incremental control flow. Preserve real byte-stream pipes, redirection and cleanup. Shell scripting is distinct from the future native userspace Lua-compatible or structured BASIC interpreter.
