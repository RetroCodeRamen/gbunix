#!/bin/sh
# Print a C compiler command that can emit freestanding i386 objects.
# Prefer installed gcc -m32. Fall back to installed clang. Do not install.
set -eu

probe() {
    cc=$1
    shift
    tmp=$(mktemp)
    printf 'int probe(void) { return 32; }\n' > "$tmp.c"
    if $cc "$@" -ffreestanding -c "$tmp.c" -o "$tmp.o" >/dev/null 2>&1; then
        rm -f "$tmp" "$tmp.c" "$tmp.o"
        return 0
    fi
    rm -f "$tmp" "$tmp.c" "$tmp.o"
    return 1
}

if command -v gcc >/dev/null 2>&1 && probe gcc -m32 -march=i386; then
    echo gcc
    exit 0
fi

if command -v clang >/dev/null 2>&1 && probe clang -target i386-unknown-none-elf -march=i386; then
    echo clang
    exit 0
fi

echo "no installed compiler can emit freestanding i386 objects" >&2
echo "gcc -m32 needs gcc-multilib; this environment will not install packages" >&2
exit 1
