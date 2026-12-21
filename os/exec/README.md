# os/exec

Go-inspired process execution on Linux (x86-64, AArch64, RISC-V), macOS
(x86-64, AArch64), and Windows (x86-64, AArch64). Arguments go
directly to the executable; no shell is inserted. Functions return `Result<T>`.

```ocean
import "os/exec";

command := exec.Command("printf", "%s", "hello world");
output := command.Output().unwrap();

// Streaming an interactive server (e.g. LSP or ACP) over pipes:
server := exec.Command("ocean", "check", "--lsp");
stdin := server.StdinPipe().unwrap();
stdout := server.StdoutPipe().unwrap();
stderr := server.StderrPipe().unwrap();
proc := server.Start().unwrap();
```

- `Command(name string, args ...string) Cmd` constructs a command.
- `LookPath(name string) Result<string>` finds an executable using PATH, or checks
  an explicit path. Implicit relative PATH results are rejected.
- `Cmd` fields:
  - `Path`, `Args` (arguments excluding argv[0]), `Dir`, `Env`, `ExitCode`,
    `Timeout`, `Cancel`, and `Process` (`Optional<Process>`).
  - `ClearEnv bool`: when true and `Env` is empty, starts the child with an
    empty environment instead of inheriting.
  - `NewProcessGroup bool`: isolates the child in its own process group
    (`setpgid(0, 0)` on POSIX, `CREATE_NEW_PROCESS_GROUP` + Job Object on
    Windows).
  - `KillOnParentExit bool`: requests automatic child termination if the parent
    exits unexpectedly (`PR_SET_PDEATHSIG` on Linux, Job Object
    `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` on Windows).
  - `MaxOutputBytes int`: caps captured output in `Output`, `CombinedOutput`,
    `RunCaptured`, and `Pipeline` (0 means unlimited).
- Environment helpers:
  - `SetEnv(key, value string)` and `UnsetEnv(key string)` modify the command's
    environment starting from `os.Environ()` unless `Env` was already set or
    `ClearEnv` is true.
- Stream & pipe helpers:
  - `SetStdin(text string)` supplies static text staged in a temporary file.
  - `StdinPipe() Result<os.File>`, `StdoutPipe() Result<os.File>`,
    `StderrPipe() Result<os.File>`, and `CombinedPipe() Result<os.File>` attach
    live OS pipes for streaming I/O (composable with `io.NewScanner`,
    `os.PollFiles`, and `encoding/json`'s `NewDecoder`/`NewEncoder`).
  - `SetStdinFile(file os.File)`, `SetStdout(file os.File)`,
    `SetStderr(file os.File)`, `NullStdin()`, `NullStdout()`, `NullStderr()`,
    and `MergeStderr()` configure stream redirection.
- Execution methods:
  - `Run() Result<int>` runs with configured or inherited streams and returns 0
    on success.
  - `Output() Result<string>` captures stdout; `CombinedOutput() Result<string>`
    captures stdout and stderr interleaved in write order. Both honor `Timeout`,
    `Cancel`, and `MaxOutputBytes`.
  - `RunCaptured() Result<OutputResult>` captures stdout and stderr separately
    into `OutputResult{Stdout, Stderr, ExitCode, Signal}` and returns it even on
    nonzero exit or signal.
  - `Start() Result<Process>` runs in the background.
- `Process` methods:
  - `Wait() Result<int>`, `WaitTimeout(timeout int) Result<int>`,
    `Poll() Result<bool>`, `IsRunning() bool`.
  - `Kill() Result<bool>` (`SIGKILL` / `TerminateProcess`),
    `SendSignal(sig int) Result<bool>` (POSIX signal),
    `Terminate() Result<bool>` (`SIGTERM` / `CTRL_BREAK_EVENT` with fallback),
    `Stop(grace int) Result<int>` (graceful terminate then kill after grace ns),
    `SignalGroup(sig int) Result<bool>`, and `KillTree() Result<bool>`.
- Pipelines:
  - `Pipeline(commands ...*Cmd) Result<string>` connects commands with real OS
    pipes and runs all stages concurrently, returning the last command's stdout.
  - `StartPipeline(commands ...*Cmd) Result<PipelineProcess>` starts a
    concurrent pipeline in the background (`Wait`, `Kill`, `Terminate`).
- `Cancellation` has `Cancel()` and `Canceled()`. Its zero value works; keep it
  at a stable address, and call `Cancel` from another thread.

A command may be executed once; a second execution attempt panics. There is no
Wasm backend. Run `ocean test os/exec` for the Unix tests, or
`python os/exec/tests/integration.py /path/to/ocean.exe` on Windows.
