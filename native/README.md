# lenslate-native (optional)

Native (Rust) versions of a few hot functions. lenslate works the same without it: `textflow.py` imports
`lenslate_native` when it is installed and otherwise runs its own Python, which stays the reference.

| Function | Python | Measured (tests/bench/bench_hotpaths.py, one text line) |
|---|---|---|
| `find_panel` | `textflow.find_panel` | 1920x1080: 2.4 ms → 0.39 ms; 3072x1728: 5.3 ms → 0.88 ms |

The results are the same to the last bit: `tests/test_native.py` runs both on thousands of random and drawn
pictures (it is skipped when the module is not built).

## Build (developers)

Needs Rust (1.85 or newer) and maturin:

    python3 -m venv /tmp/ln && . /tmp/ln/bin/activate
    pip install maturin numpy
    cd native && maturin develop --release     # builds and installs into the active venv
    cd .. && python3 -m unittest tests.test_native
    python3 tests/bench/bench_hotpaths.py            # with the module
    python3 tests/bench/bench_hotpaths.py --python   # the Python alone, to compare

`maturin build --release` writes an abi3 wheel (`cp312-abi3`, any CPython 3.12+) to `native/target/wheels/`.
To run lenslate without the module while it is installed, set `LENSLATE_NO_NATIVE=1` (the test suite clears
`LENSLATE_*` variables, so the tests switch it with `textflow.native` instead).

Not wired into install.sh or the AppImage yet.
