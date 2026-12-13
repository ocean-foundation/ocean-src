# internal/native

Private to the standard library; its API can change at any time.

`native.oc` declares the C library and Win32 functions the standard library
calls, as `@export extern` declarations inside `@target` blocks: each declaration
exists on the applicable targets, with its C parameter and result types.
For JS/Wasm, a declaration the Ocean runtime does not define, such as `read`,
becomes a host import. The runtime defines `write` itself and forwards output to
the `env.ocean_write(fd, pointer, length)` import. Hosts must supply every
import the finished module lists. Other standard packages call them under their C names
(`native.openat(...)`, `native.GetLastError()`) from matching target blocks;
earlier capitalized integer-address wrappers (such as `Realpath` and `Readdir`)
were removed in favor of these typed declarations.
On x86-64 macOS, `@symbol("...")` attributes bind the 64-bit inode symbols the SDK
headers select (such as `stat$INODE64`), so structures use the 64-bit inode
layouts on every macOS target.

It also declares the C structures those functions read and write (`StatBuf`,
`Dirent`, `Timespec`, `Sigset`, and the Win32 structures), per target where
their layout differs. After changing either, run
`OCEAN_SRC="$PWD" ocean check --all-targets ./internal/native` from the
repository root to type-check the declarations for every target; `layout_test.oc`
pins sizes and offsets when `OCEAN_SRC="$PWD" ocean test ./internal/native` runs
on each native target host.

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
