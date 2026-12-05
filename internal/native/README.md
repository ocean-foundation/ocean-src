# internal/native

Private to the standard library; its API can change at any time.

`native.oc` declares the C library and Win32 functions the standard library
calls, as `export extern` declarations inside target blocks: each declaration
exists only on the targets that provide the function, with its C parameter and
result types. Other standard packages call them under their C names
(`native.openat(...)`, `native.GetLastError()`) from matching target blocks.
On x86-64 macOS, `asm("...")` labels bind the 64-bit inode symbols the SDK
headers select (such as `stat$INODE64`), so structures use the 64-bit inode
layouts on every macOS target.

The same file keeps capitalized wrappers (`native.Stat`, `native.WinGetLastError`)
with the older convention: every argument and result is an `int`, pointers are
passed as addresses, and a target without the function returns -1, including
Wasm. Run `ocean check --all-targets` after changing either, so the declarations
for every target are checked.

`helpers.oc` converts strings (C strings and UTF-16 for Win32), reads errno and
its message, and reads native structure fields.

To check an entire AArch64 Linux program with the CI compiler, run both
commands on an AArch64 Linux host from the directory of a program that imports
a native-backed package:

```sh
ocean build --emit-llvm -o /tmp/native-aarch64.ll .
clang --target=aarch64-unknown-linux-gnu -c -O1 -x ir /tmp/native-aarch64.ll -o /tmp/native-aarch64.o
```

To compile the monotonic clock for all seven native targets, run the CI
check from the standard-library checkout with Ocean and a multi-target Clang.

```sh
python3 net/http/tests/assembly.py /path/to/ocean "$(command -v clang)"
```
