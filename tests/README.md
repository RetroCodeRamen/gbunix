# Regression tests

Run from the repository root with Python 3:

```sh
python3 build.py
python3 -m tools.make_demo_save
python3 -m tests.test
python3 -m tests.test_terminal
python3 -m tests.test_pyboy
```

PyBoy tests need PyBoy; screenshot capture additionally needs Pillow.
SDCC-dependent suites require a compatible compiler (some take its path as an argument).
Tests are executable modules, not a pytest-discovery suite: several have top-level
assertions or share helpers. Keep new tests here and run them from the root.
Historical results are in TEST-RESULTS.txt.
