# os/pty

Cross-platform pseudo-terminal (PTY) process management on Linux (`x86_64`,
`aarch64`, `riscv64`), macOS (`x86_64`, `aarch64`), and Windows (`x86_64`,
`aarch64` via ConPTY). Not available on WebAssembly.

```ocean
import "io";
import "os/exec";
import "os/pty";

cmd := exec.Command("/bin/sh", "-c", "printf 'hello from tty\\n'");
session := pty.Start(&cmd, 24, 80).unwrap();
defer session.Close();
output := io.ReadAll(&session).unwrap() -> string;
session.Wait().unwrap();
```

- `Start(cmd *exec.Cmd, rows int, cols int) Result<PTY>` launches `cmd` attached
  to a new pseudo-terminal with the given initial window size (`rows x cols`).
  Respects `cmd.Dir`, `cmd.Env`, `cmd.ClearEnv`, `cmd.Timeout`, and `cmd.Cancel`.
- `StartCommand(name string, rows int, cols int, args ...string) Result<PTY>`
  is a shorthand for `exec.Command` + `pty.Start`.
- `Open(rows int, cols int) Result<Pair>` allocates a POSIX master/slave PTY
  pair (`Pair{Master, Slave os.File}`). Unsupported on Windows (use `Start` for
  ConPTY).
- `PTY` implements `io.Reader` (`Readchunk`, mapping Linux `EIO` on child exit
  to EOF) and `io.Writer` (`Write`), and exposes `Reader() os.File` (raw handle
  for `os.PollFiles`; note that direct `os.File` reads on Linux report `EIO` as
  an error rather than EOF when the slave closes), `Writer() os.File`,
  `PollRead() Result<int>`, `Resize(rows, cols int) Result<bool>`,
  `Wait() Result<int>` (drain PTY output before or alongside `Wait` so a child
  writing more than the PTY buffer does not block),
  `WaitTimeout(timeout int) Result<int>`, `Poll() Result<bool>`,
  `Kill() Result<bool>`, `Terminate() Result<bool>`,
  `SendSignal(sig int) Result<bool>`, and `Close()`.
