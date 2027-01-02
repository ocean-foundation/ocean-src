# Ocean-src

The standard library for the [Ocean programming language](https://ocean-lang.dev).
Use this source tree with the matching `ocean` compiler (`OCEAN_SRC` selects it).
It is loaded as Ocean source; do not precompile it. See the `ocean` compiler source at [ocean-foundation/ocean](https://github.com/ocean-foundation/ocean).

Nightly releases are coordinated by the `ocean` compiler repository every day at 00:00 UTC using both
repositories' `main` commits. A change in either repository creates matching
`nightly-YYYY.MM.DD` tags dated for the preceding UTC day and builds the release
(for example, the December 1 run is named for November 30). Unchanged sources skip builds
until 30 days have passed since the last published nightly. There is no nightly
branch; install the stdlib tag matching the compiler release, rather than mixing
arbitrary revisions. The compiler repository's dedicated deploy key writes the
stdlib tag; this repository does not run a second nightly scheduler.

`io` has no `extern` declarations. Its public printing and formatting functions
keep their existing signatures. Stdout is implemented with platform assembly:

| Platform | Architectures | Interface |
| --- | --- | --- |
| Linux | `x86_64`, `aarch64`, `riscv64` | `write` system call |
| macOS | `x86_64`, `aarch64` | Darwin `write` system call |
| Windows | `x86_64`, `aarch64` | `GetStdHandle` and `WriteFile` called from assembly |

Partial writes are completed and interrupted Unix writes are retried. Other
write failures return error Results. Unimplemented architecture/platform combinations report
unsupported stdout rather than silently dropping nonempty output. Windows uses
the stable Win32 API instead of version-dependent raw syscall numbers; link
`kernel32` when manually linking emitted LLVM (`-lkernel32`). The compiler adds
this library to native Windows executable links.

`io.Print`, `io.Println`, `io.Sprint`, and the formatted-output functions render
mutable `[]i8` values as comma-separated decimal bytes, for example `[1, 5, 3]`.
Strings still print as text; convert with `bytes -> string` for textual output.
Use the matching compiler, which distinguishes concrete `string` and `[]i8`
type-switch cases.

Float formatting is implemented in Ocean, with exact IEEE binary64 conversion
and round-to-nearest, ties-to-even decimal rounding. It handles subnormals,
signed zero, infinities and NaNs independently of the C locale. Default printed
floats use two decimal places. The internal `sprintFloat(x, -1)` formatter uses
17 significant digits for round trips. This removes `snprintf` from the library;
the compiler runtime and boxed values still use native libraries/libffi.

This library requires compiler support for `${name}` read/write scalar memory
operands in `asm architecture/platform { ... }`, aligned asm entry stacks, and
red-zone protection around native calls. See `skills/ocean/SKILL.md` in the
compiler checkout for operand rules and reserved registers.

The OS interfaces follow the [Linux syscall ABI](https://man7.org/linux/man-pages/man2/syscall.2.html),
[Darwin syscall definitions](https://github.com/apple-oss-distributions/xnu/blob/main/libsyscall/custom/SYS.h),
and Microsoft's [GetStdHandle](https://learn.microsoft.com/en-us/windows/console/getstdhandle)
and [WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile)
contracts.

## Target platform and Windows paths

`os.OS()` and `os.Arch()` report the program's target. OS names include `linux`,
`macos`, and `windows`. Architecture names include `x86_64`, `aarch64`, and
`riscv64`. A JavaScript-hosted WebAssembly build reports `js` and `wasm`.
`os.ExeSuffix()`, `os.PathSeparator()` and `os.PathListSeparator()` give the
target's executable suffix and separators. Other standard-library packages use
`os.OS()` rather than their own detection code.

Windows-specific functions use Unicode paths and return an error on other targets.

- `os.WindowsKnownFolder(id)` resolves the filesystem path for a Windows
  [known-folder GUID](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid)
  for the current user. It accepts GUIDs with or without braces and follows folder
  redirection. An unavailable or virtual folder without a path returns an error.
- `os.WindowsLookupEnv(name)` reads a Unicode environment variable.
- `os.WindowsStat(path)` reports whether a path exists and whether it is a directory.
- `os.WindowsMkdir(path)` creates a directory under an existing parent.
- `os.WindowsReadDir(path)` lists names and directory attributes in filesystem order.
- `os.WindowsRename(from, to)` moves a file on the same volume and replaces an existing file.
- `os.WindowsRemove(path)` deletes a file or an empty directory.

## Input scanning and files

Recoverable standard-library I/O failures return `Result<T>`. Use `.unwrap()` to
panic on an error, or inspect the error variant to recover. `Close()` and
`Setpos()` return no value and panic on failure; neither returns `Result<unit>`.

`os.Stdin()`, `os.Stdout()`, and `os.Stderr()` return `Result<os.File>`.
Stdin is readable; stdout and stderr are writable and cannot be scanned.
`os.Open(path string, mode os.FileMode)` also returns `Result<os.File>`.
Modes are `Read`, `Write` (create/truncate), `ReadWrite` (create without
truncating), `Append`, and `ReadAppend`. Binary counterparts are `Binary`
(read-only), `BinaryWrite`, `BinaryReadWrite`, `BinaryAppend`, and
`BinaryReadAppend`. `io.NewScanner(file)` panics for binary, closed, or
nonreadable files. Copies share native cursor, close state and EOF state.

```oc
package main;
import "io";
import "os";

func main() {
    file := os.Open("input.txt", os.FileMode.Read).unwrap();
    scanner := io.NewScanner(file);
    line := scanner.Scanln().unwrap();
    io.Println(line).unwrap();
    file.Close();
}
```

`io.Scan()` and `io.Scanln()` return `Result<string>` using a shared stdin
scanner. Scanner `Scan()`, `Scanln()`, and `Scanc(delimiter i8)` likewise return
`Result<string>`. They consume the delimiter and return an empty string when it
is immediately encountered. Scan stops at ASCII whitespace; Scanln stops at
newline or EOF; a preceding CR is retained. Scanc stops at the requested
byte or EOF. EOF is a successful result, including an empty string.

`scanner.Scann(n)` returns `Result<io.ScanResult>`, with `Bytes i8[]` and
`End bool` fields. It reads up to n bytes; End is true when EOF prevents filling
the request. Unlike File.Readn, the scanner buffer contains only bytes read.
Zero reads succeed without consuming input; negative sizes panic.
`HasNext()`, `HasNextln()`, and `HasNextc(delimiter)` return `Result<bool>`.
They inspect buffered input and check OS readiness without waiting for more
input, returning true for a complete delimited segment or remaining EOF data.
Readiness errors return errors rather than false. Readiness is a snapshot;
another reader can consume data before a subsequent scan.

## Byte reads, binary files, and file positions

| File method | Return value and behavior |
| --- | --- |
| `Read()` | `Result<int>`: unsigned byte 0–255, or -1 at EOF |
| `Readn(n)` | `Result<os.ReadResult>`: `Bytes array<i8>` of length n, `End bool` for early EOF; unused bytes are zero-filled |
| `Readend()` | `Result<[]i8>`: current position through EOF, advances cursor |
| `Readall()` | `Result<[]i8>`: entire file, preserves cursor and previous EOF state |
| `Readchunk(n)` | `Result<[]i8>`: up to n bytes; successful empty buffer at EOF |
| `Size()` | `Result<int>`: size in bytes, requires a seekable file |
| `PollRead()` | `Result<int>`: OS readiness information without blocking |
| `Write(text)` | `Result<int>`: number of bytes written |
| `Close()` | Closes the shared file; repeated close succeeds; native failure panics |
| `Setpos(position)` | Sets next byte offset from 0 through size inclusive; bounds and native failures panic |

```oc
file := os.Open("data.bin", os.FileMode.Binary).unwrap();
read := file.Readn(16).unwrap();
bytes := read.Bytes;
shortRead := read.End;
file.Setpos(0);
wholeFile := file.Readall().unwrap();
file.Close();
```

Read, Readn and Readend advance the shared position. Readall attempts to restore
the cursor even after a read failure; restoration failure returns an error and
invalidates buffered scanner state. Setpos also invalidates scanner buffers.
Another Read after EOF has already been reported panics. Negative sizes panic.
Read, Readn, Readend, Readall, Readchunk and PollRead panic on a closed file or
one without read access; Write panics without write access, and Size panics on a
closed file. Native I/O errors return error Results, not EOF. Failed operations
can have consumed bytes or written part of the output.
Close failures are not retried because the OS may already have released the handle.

`File.IsOpen()`, `CanRead()`, `CanWrite()`, and `IsBinary()` return bool.
`os.FromDescriptor(fd, readable, writable)` adopts a native descriptor as a text
stream; negative descriptors panic. `File.NativeHandle()` returns the native
handle and panics when closed. Keep one scanner per stream and avoid mixing its
buffered reads with direct reads or writes.

`io.Print`, `Println`, `Printf`, and `Printfln` return `Result<int>` containing
the emitted byte count, including a newline where applicable. `io.Sprintf`
returns `Result<string>`; an argument-count mismatch such as `Sprintf("{}")`
panics in `Sprintf`, `Printf`, and `Printfln` rather than returning an error.
`io.Sprint` remains a plain string conversion. Unix writes retry interruptions;
other native output failures return errors.

## Built-in Optional

`Optional<T>` is provided by the compiler and requires no import or
standard-library source file:

```ocean
enum Optional<T> { none, value(T) }
```

Construct a present value with `Optional<int>.value(42)` and an absent value
with `Optional<int>.none`. The former `Some` and `None` variant names are no
longer supported. Uninitialized optionals and `zero(Optional<T>)` are `none`.
Assigning `null` selects `none`, which compares equal to `null`.
`Optional<*int>.value(zero(*int))` and `Optional<any>.value(null)` are still present; raw `*T` and unsized `buffer<T>` are non-nullable (use `Optional<*T>` or `Optional<buffer<T>>`).

`hasValue() bool` returns true for `value` and false for `none`.
`unwrap() T` returns the present payload and panics on `none`, attributed to
the caller. Payloads follow ordinary value-copy and ownership rules. Conditional
unpacking (`if (v := optional.value())`), matching (`Optional.value(v)` /
`Optional.none`), and enum comparisons also work. The lowercase variants and
methods are public built-ins regardless of package capitalization rules.
A user declaration can shadow `Optional`.

## Built-in Result and number parsing

`Result<T>` is available without imports or standard-library files. It is the
compiler-owned equivalent of:

```ocean
enum Result<T> { value(T), error(string) }
```

Construct values with explicit type arguments, for example
`Result<int>.value(42)` or `Result<float>.error("invalid number")`. Use normal
variant comparisons, extraction, and `match` to inspect either case. Its
lowercase variants and methods are public language built-ins, independent of
package capitalization rules; ordinary package members retain those rules.
`result.error()` is an instance accessor; `Result<T>.error(message)` still
constructs an error variant. The built-in accessor is an exception to the ban
on methods sharing enum variant names.
A user-declared Result may shadow the built-in name and remains a distinct type.

| Method | value case | error case |
| --- | --- | --- |
| `hasError() bool` | Returns false | Returns true |
| `error() string` | Panics | Returns the stored error string |
| `unwrap() T` | Returns the payload | Returns a panic containing the stored error string, attributed to the caller |
| `unwrapOrElse(fallback T) T` | Returns the payload | Returns the provided fallback value |
| `unwrapOrZero() T` | Returns the payload | Returns `zero(T)` |

`unwrapOrElse` accepts a value, not a callback; its argument is evaluated with
normal function-call rules even when the Result holds a value. Payloads and
fallbacks retain ordinary value-copy and ownership behavior. `zero(T)` follows
Ocean's existing zero semantics, including the zero-address pointer `zero(*T)` (`0x0`).

```ocean
package main;
import "io";

func main() {
    count := io.ParseInt("42").unwrap();
    ratio := io.ParseFloat("1.25e-2").unwrapOrElse(0.0);
    result := io.ParseInt("not a number");
    match(result) {
        Result<int>.value(value) => io.Println(value);
        Result<int>.error(message) => io.Println(message);
    }
    io.Println(count, " ", ratio);
}
```

`io.ParseInt(text string) Result<int>` parses the entire string as a signed
base-10, 64-bit integer. It accepts an optional leading `+` or `-` and one or more
ASCII decimal digits, including leading zeros. Both -9223372036854775808 and
9223372036854775807 are supported. Empty input, a sign alone, whitespace, digit
separators, base prefixes, fractions, trailing characters, and overflow produce
an error Result instead of panicking.

`io.ParseFloat(text string) Result<float>` parses a binary64 value from an
optional sign, decimal digits with an optional point, and an optional signed
`e`/`E` exponent. At least one digit is required; `.5`, `1.`, and `-1.25e2` are
valid. It also accepts case-insensitive `nan`, `inf`, and `infinity`, with an
optional sign. Whitespace, separators, hexadecimal forms, malformed exponents,
and trailing characters are rejected.

Finite decimal values round to the nearest representable float, with ties to
even. Subnormals are supported; sufficiently small magnitudes underflow to
signed zero. Finite overflow returns an error rather than infinity; explicit
`inf` is a successful value. Parsing is implemented in Ocean, independent of
libc parsing and locale. Current error messages distinguish invalid input from
out-of-range input. Only calling unwrap on an error turns that error into a
panic; unwrapOrElse and unwrapOrZero provide non-panicking fallbacks.

Use the matching updated compiler and io sources together. Result is embedded
in the compiler; ParseInt and ParseFloat are provided by the standard-library io
package. Existing compiler build/install and native library requirements remain
unchanged.

`io.Sprint` and the print/format functions support unsigned `uint`/`u64`,
`u32`, `u16`, and `u8` values as decimal strings across their full ranges,
including 18446744073709551615 for `uint`/`u64`.

The other float types print with two decimal places like `float`: `f16`,
`bf16`, `f128`, and `f80` (x86-64 only), exactly and without libc. Built-in
complex values print as `(re+imi)`, such as `(1.50-2.00i)` (defined types over
complex use struct formatting unless explicitly converted to a built-in complex
type). `io.ParseFloat32`,
`ParseFloat16`, `ParseBFloat16`, `ParseFloat128` and `ParseFloat80` parse
with `ParseFloat`'s grammar, rounding once to the nearest value of their type
(ties to even), and `io.FormatFloat32`, `FormatFloat16`, `FormatBFloat16`,
`FormatFloat128` and `FormatFloat80` print up to 9, 5, 4, 36 and 21 significant
digits that round-trip finite values, and `inf`/`-inf` for infinities. The `nan` spelling
canonicalizes NaNs and does not preserve their payloads.

## Native threads and synchronization

`threads` provides native function spawning, completion queries, joins, explicit
parking/waking, and cooperative termination. Main has ID 0. `sync` supplies
zero-value mutexes and wait groups. `os.Exit(code)` immediately terminates the
whole process and all threads, without running deferred calls.

Use these packages with the matching updated compiler. Linux/macOS use pthreads
and Windows uses Win32 APIs; Wasm rejects native threading and synchronization.

JavaScript/Wasm hosts using `io` float formatting (including `FormatFloat`) must
provide the compiler-rt integer shift imports `env.__ashlti3` and
`env.__lshrti3`. The merged C-interop compiler still emits these imports even
though the formatter splits variable shifts into 64-bit halves. Each helper
takes `(resultPointer: i32, low: i64, high: i64, shift: i32)`, returns nothing,
and stores the 128-bit result as two little-endian 64-bit halves in linear
memory. The JavaScript host uses BigInt for the i64 arguments. See
[`net/http/tests/wasm.py`](net/http/tests/wasm.py) for working implementations
and the other compiler-rt helpers a program may require. Hosts should inspect
`WebAssembly.Module.imports` for their compiled module; missing helpers prevent
instantiation, even before the formatting function runs.
Only programs requiring the native runtime receive it and POSIX `-pthread`
linking. See [threads](threads/README.md) and [sync](sync/README.md) for API,
cancellation, ownership, and shutdown behavior.

## Terminal applications

[`term/tui`](term/tui/README.md) provides a Bubble Tea style application loop
with a `Model` interface (`Init`, `Update`, `View`), asynchronous `Cmd` effects,
thread-safe message delivery, keyboard/resize events, and terminal rendering.
Commands use native threads; updates stay on the application thread. See the
[counter example](term/tui/examples/counter/main.oc) and package documentation
for lifecycle, I/O, and cancellation rules.

[`time`](time/README.md) provides `Sleep(nanoseconds int)` and nanosecond-based
units: `time.Sleep(10 * time.Millisecond)`. Unit values are
`const int` bindings.

[`math`](math/README.md) provides floating-point trigonometry, powers,
logarithms, roots, rounding, and IEEE helpers without C extern functions.
`math.Pow(x float, y float) float` accepts fractional exponents. Native assembly
accelerates fractional powers on x86-64 and square roots on supported native
architectures; portable Ocean routines cover the remaining paths. It also
converts the other float types to and from their bits,
[`math/cmplx`](math/cmplx/README.md) provides complex128 functions, and
[`math/rand`](math/rand/README.md) provides pseudo-random number generation.

## HTTP, JSON, and processes

- [`net/http`](net/http/README.md): HTTP/1.1 and verified HTTPS, overall timeouts,
  cancellation, incremental framing, and response limits. Uses libcurl 7.68+
  (TLS + asynchronous DNS) across seven native targets. Wasm compilation uses
  a host-supplied RoundTripper instead of native libcurl/thread imports.
- [`net/ws`](net/ws/README.md): async WebSocket client and server implementing
  RFC 6455, `permessage-deflate` (RFC 7692), and HTTP/2 Extended CONNECT
  (RFC 8441), with `net/http` upgrade integration, same-origin defaults, and
  `ws://`/`wss://` support.
- [`encoding/json`](encoding/json/README.md): JSON Marshal, Unmarshal, Valid,
  precise Number values, heterogeneous arrays, objects, and struct encoding.
- [`os/exec`](os/exec/README.md): Command, LookPath, Run, Output, and
  CombinedOutput, with working-directory and environment configuration on
  all seven native targets.

These packages use `Result<T>` for recoverable errors. See each package's README
for its supported subset of the Go APIs. `io.FormatFloat(value float) string`
provides locale-independent round-trip float formatting used by JSON.
Run `OCEAN_SRC="$PWD" ocean test ./... --notty` from this checkout. The HTTP
integration tests use local loopback servers. [HTTP validation](net/http/README.md#validation)

## Files, directories and the environment

`os` also provides path-based file-system operations, each returning a `Result`
whose error names the operation, the path and the system's reason (for example
`os: mkdir data: File exists`): `Stat`/`Lstat` (`FileInfo` with `Name`, `Size`,
`Mode`, `ModTime` in Unix nanoseconds, and `IsDir`/`IsRegular`/`IsSymlink`/`Perm`),
`Exists`, `IsDir`, `ListDir` (sorted names), `Mkdir`, `MkdirAll`, `Remove`,
`RemoveAll` (does not follow links; a missing path succeeds), `Rename`, `Chmod`,
`Getwd`, `Chdir`, `Realpath`, `Executable`, `TempDir`, `MkdirTemp`, `CreateTemp`,
`ReadFile` and `WriteFile`. Environment access is `Getenv`, `LookupEnv`,
`Setenv` and `Unsetenv`; `Getpid` returns the process ID.

On POSIX, `Getenv`, `LookupEnv`, `Setenv`, and `Unsetenv` coordinate through
an internal lock. Programs that also access the environment through native
code must coordinate those accesses separately.

`RemoveAll` may leave a partially deleted tree on error. On POSIX, coordinate
with other writers to keep the tree and its path components stable throughout
deletion. The final system call removes a name relative to an open parent
directory.

Use `StageRemoval(path, stagingDir)` to move an entry before deleting it.
On Linux, macOS, and Windows it uses a single same-filesystem rename into a
unique private slot. Supply an existing, trusted staging directory with a
stable path. The result is the slot's absolute path, or an empty string if
the source was missing. The slot contains the moved item as `entry`. Call
`RemoveAll(slot)` to clean up and keep the slot path if cleanup needs a retry. A replacement created at the original
path after the move is outside that cleanup. Writers with existing access
inside the moved tree still need coordination if its contents must stay stable.

These call the C library or Win32 through `internal/native` (UTF-16 wide APIs
on Windows, so any Unicode path works). On Wasm they return errors.

Other packages: `strings`, `strconv`, `sort`, `unicode`, `unicode/utf8`, `path`
and `os/signal`, each documented in its directory's README.
