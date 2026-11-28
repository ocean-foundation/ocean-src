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
- `Cmd` has `Path`, `Args` (arguments excluding argv[0]), `Dir`, `Env`, and
  `ExitCode` fields. Empty Dir inherits the working directory. Empty Env inherits
  the environment; a nonempty Env replaces it with `KEY=value` strings.
- `Run() Result<int>` inherits standard streams and returns the zero exit code on
  success. `Output() Result<string>` captures stdout and inherits stderr.
  `CombinedOutput() Result<string>` captures stdout and stderr in one file,
  preserving their write order.

- `SetStdin(text string)` supplies the command's standard input (staged in a
  temporary file, so any size is accepted); otherwise stdin is inherited.
- `Start() Result<Process>` runs the command in the background with inherited
  stdout/stderr. `Process` has `Pid`, `ExitCode` and `Signal` fields and the
  methods `Wait() Result<int>` (blocks; errors like `Run` on failure; repeatable),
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

There are no pipes between processes, no output capture for started
processes, no context cancellation or timeout (use `Poll` and `Kill`), and no
Wasm backend. Empty Env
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
