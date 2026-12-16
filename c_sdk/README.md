# GB/UNIX C SDK — alpha 0.4.0

This is a real experimental native-code compiler for a restricted subset of C. It uses the host C preprocessor and pycparser to parse source, then generates SM83 machine instructions and packages them as GBX/4. It does not execute C on the host, interpret C on the handheld, or select prewritten binary templates. This is not SDCC or a standards-conforming C compiler. SDCC/GBDK could not be installed or downloaded in the build environment; integration is still a development goal.

## Build

Requires Python 3, pycparser (tested 3.0), and `cpp` (GCC preprocessor on Linux, or a compatible `cpp` executable on PATH). On Windows, use WSL or an equivalent environment. No Game Boy assembler is required for this SDK.

```
python -m pip install -r c_sdk/requirements.txt
python build.py
python c_sdk/build_apps.py
python make_demo_save.py
python test_c.py
```

Compile any supported C source independently:

```
python c_sdk/cc.py c_sdk/examples/chello.c hello.gbx --name hello
python save_tool.py import gbunix-0.4.0-demo.sav hello.gbx myhello new.sav --bin
```

Close the emulator before replacing its raw battery save with `new.sav` (renamed to match the ROM). Then type `myhello one two`. `argv[0]` is the compile-time name, not the invocation path; subsequent entries are split on ASCII spaces. Quoting/escaping is not implemented. `argv[argc]` is null. The shell limits command input to 37 characters.

## Supported C subset

- Functions, direct calls, `main(void)` or `main(int argc, char **argv)`, local/global scalar variables, fixed-size one-dimensional arrays, pointers, address/dereference, pointer indexing, string and character literals.
- If/else, while, for, break, continue, return, arithmetic addition/subtraction, bitwise &, |, ^, logical operators and comparisons, increment/decrement, compound assignments for supported operators.
- All integer values use 16-bit modular arithmetic except `char` storage, which is unsigned 8-bit. Relational comparisons are **unsigned even for `int`**. Use `== -1` to test I/O failure. No general signed arithmetic semantics, multiplication/division/modulo, shifts, floating point, structs/unions, enums, typedefs, function pointers, variadics, switch, recursion or multiple translation units. Some syntax may parse but is not supported; this compiler is experimental and does not comprehensively validate C semantics or pointer safety. Local and parameter storage is static; no recursion or reentrancy. Zero-initialized image, code, static storage and heap share 4096 bytes. Kernel stack is separate but finite; avoid large expression depth. Return value low byte is shell exit status. `exit()` currently supported directly in main only. `malloc` uses a bump allocator and all memory is reclaimed at exit; no `free`.
- Header names are familiar but interfaces are intentionally partial; no standard FILE abstraction, printf, live stdin, pipes, redirection, errno or complete POSIX compatibility. `fgetc` takes a numeric file descriptor, not FILE*. stdout/stderr (1/2) are the same terminal; fd 0 is reserved, and reads from it return -1. Files are descriptors 3–6. `open(path,0)` opens an existing file, `open(path,1)` creates or opens; this is not POSIX flag semantics or enforced read-only open. Use `truncate(fd)` explicitly for replacement. `seek` is absolute and cannot exceed EOF. `read`/`write` split requests into <=255-byte kernel calls; count limit 32767; return actual count or -1. `puts` appends newline; `print` does not. `print_uint` prints decimal 0–65535. No native app is isolated from kernel memory.

## Utility provenance

See PORTS.md. `wc` and `cmp` are adapted from the identified FUZIX utility designs/source, with restricted command-line functionality. `head` and `grep` are original compatible subsets, not copied FUZIX source. `true` and `false` are trivial equivalent implementations. All are distributed as C source and independently compiled GBX files.
