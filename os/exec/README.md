# os/exec

Go-inspired process execution on Linux (x86-64, AArch64, RISC-V), macOS
(x86-64, AArch64), and Windows (x86-64, AArch64). Arguments go
directly to the executable; no shell is inserted. Functions return `Result<T>`.

```ocean
import "os/exec";

command := exec.Command("printf", "%s", "hello world");
output := command.Output().unwrap();
command = exec.Command("/bin/sh", "-c", "printf '%s' \"$GREETING\"");
command.Env = []string{"GREETING=hello"};
command.Dir = "/tmp";
output = command.CombinedOutput().unwrap();
```

- `Command(name string, args ...string) Cmd` constructs a command.
- `LookPath(name string) Result<string>` finds an executable using PATH, or checks
  an explicit path. Implicit relative PATH results are rejected.
- `Cmd` has `Path`, `Args` (arguments excluding argv[0]), `Dir`, `Env`,
  `ExitCode`, `Timeout`, `Cancel`, and `Process` fields. `Process` is an
  `Optional<Process>` set when the command starts in the background (`Start`,
  or `Run` with a `Timeout` or `Cancel`). Empty Dir inherits the working directory. Empty Env inherits
  the environment; a nonempty Env replaces it with `KEY=value` strings.
- `Run() Result<int>` inherits standard streams and returns the zero exit code on
  success. `Output() Result<string>` captures stdout and inherits stderr.
  `CombinedOutput() Result<string>` captures stdout and stderr in one file,
  preserving their write order.

- `Timeout` (nanoseconds; 0 means none) and `Cancel *Cancellation` bound `Run`
  and the `Wait` of a process started from the command. When the timeout
  passes or the cancellation fires, the process is killed and the call returns
  `exec: command timed out` or `exec: command canceled`; `ExitCode` is -1.
  If that kill fails, the call returns at once with an error ending in
  `and the process could not be killed`; the child may still be running, so
  stop and reap it through `Cmd.Process` (`Kill`, then `Wait`).
  `Output` and `CombinedOutput` don't support them yet: with either set they
  return an error without starting the process (see below).
- `Cancellation` has `Cancel()` and `Canceled()`. Its zero value works; keep it
  at a stable address, and call `Cancel` from another thread.
- `Pipeline(commands ...*Cmd) Result<string>` runs commands in order, feeding
  each command's standard output to the next one's standard input, and returns
  the last output. Only the first command may use `SetStdin`. Errors name the
  failing stage, such as `exec: pipeline command 2: ...`.
- `SetStdin(text string)` supplies the command's standard input (staged in a
  temporary file, so any size is accepted); otherwise stdin is inherited.
- `Start() Result<Process>` runs the command in the background with inherited
  stdout/stderr. `Process` has `Pid`, `ExitCode` and `Signal` fields and the
  methods `Wait() Result<int>` (blocks; errors like `Run` on failure; repeatable),
  `WaitTimeout(timeout int) Result<int>` (like `Wait`, but kills the process
  if it is still running after `timeout` nanoseconds),
  `Poll() Result<bool>` (non-blocking completion check) and `Kill() Result<bool>`
  (SIGKILL or TerminateProcess). Always `Wait` to release the process. After a
  signal exit `ExitCode` is -1 and `Signal` holds the number (POSIX only).
  Copies share the process and its completion result. Each copy updates its
  result fields when its own `Wait` or `Poll` observes completion.
  `Wait`, `Poll`, and `Kill` panic on an uninitialized `Process`. `Kill`
  returns an error if the process has already finished and been collected.

A command may be executed once. A second execution attempt panics, even if
the first attempt failed. Missing executables, invalid NUL-containing
arguments/paths/environment entries, spawn failures, wait failures, and nonzero
or signal exits return errors. ExitCode is -1 before completion or on a signal,
otherwise the process's exit code. Output methods return an error on a nonzero
exit and do not return partial output alongside that error.

Output capture uses temporary files rather than pipes, so a child producing
more than a pipe buffer of output does not deadlock. Temporary files and spawn
actions are released, and interrupted waits are retried. Output is returned
as an owned string, including embedded NUL bytes.

`Pipeline` stages each command's output in memory and runs the commands one
after another rather than concurrently, so every stage must finish on its own
(a stage that waits for more input than it receives will block). Started
processes cannot capture their output, and `Output`/`CombinedOutput` cannot
take a `Timeout` or `Cancel`: the compiler's process bridge only captures
output for commands it runs to completion. These APIs are shaped so that a
bridge with capture for started processes and real pipes can back them later
without changes. There is no Wasm backend. Empty Env
cannot request an empty child environment. Child output capture requires a
writable system temporary directory and has no output-size bound.

Run `ocean test os/exec` for the Unix utility tests. On Windows, run
`python os/exec/tests/integration.py /path/to/ocean.exe`; it compiles a small
native fixture with Clang and tests arguments, replacement environments, working
directories, exit codes, and large output without PowerShell startup overhead.
Each invocation logs START/DONE markers, the command, exit code, and elapsed
time. Timeout reports retain the last START marker. No network access is needed.
Use the matching compiler and this standard-library source tree.

The matching compiler supplies the native process bridge: POSIX spawn on Unix
and Unicode CreateProcess on Windows. `SetStdin` and `Start` use the bridge's
`ocean_process_run_input`, `ocean_process_start`, `ocean_process_wait` and
`ocean_process_kill` entry points, so they need a compiler that provides them. Windows argument quoting preserves spaces,
quotes and backslashes without invoking a shell.
