#!/usr/bin/env python3
"""Build the GB/UNIX ROM using the kernel emitter."""
import runpy

if __name__ == "__main__":
    runpy.run_module("kernel.build", run_name="__main__")
