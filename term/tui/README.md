# tui

Import `"term/tui"`. A terminal application follows the model/update/view pattern
of [Bubble Tea](https://github.com/charmbracelet/bubbletea). Native commands use
`threads`; terminal setup and sizing use `term`.

```ocean
interface Model {
    Init() Cmd;
    Update(message Msg) (Model, Cmd);
    View() string;
}
type Msg = any;
type Cmd = func() Msg;
```

`Init` returns the first effect. `Update` handles one message and returns the next
model and effect. `View` describes the current display. These methods run
serially on the thread calling `Run`. A value model returns a modified copy from
Update; a pointer model mutates its state and returns the same pointer. Models
satisfy the interface structurally; no callback adapters are needed.

Commands run on native workers and return messages to Update. Keep model
mutation in Update. Capture command inputs as snapshots rather than accessing
mutable model state from a command. Messages own copies of strings and other
value collections; pointers in messages still borrow their pointees.

## Example

```ocean
package main;
import "term/tui";
import "io";
import "time";

struct counter { count int; }
struct tickMsg {}
func (model counter) Init() tui.Cmd { return tui.Tick(time.Second, tickMsg{}); }
func (model counter) Update(message tui.Msg) (tui.Model, tui.Cmd) {
    switch (event := message.(type)) {
        case tui.KeyMsg:
            if (event.Key == "ctrl+c" || event.Text == "q") return model, tui.Quit;
            if (event.Key == "up") model.count++;
        case tickMsg:
            model.count++;
            return model, tui.Tick(time.Second, tickMsg{});
    }
    return model, tui.NoCmd;
}
func (model counter) View() string {
    return "Count: " + io.Sprint(model.count) + "\n↑ to increment, q to quit";
}
func main() {
    program := tui.NewProgram(counter{}, tui.Options{AltScreen: true});
    final := program.Run().unwrap();
    // final is a Model interface; final.(counter) retrieves the final value.
}
```

Run the complete [counter example](examples/counter/main.oc) with
`ocean run term/tui/examples/counter` from the library checkout.

## Program

| API | Behavior |
| --- | --- |
| `NewProgram(model Model, options ...Options) Program` | Construct a single-use program; accepts zero or one Options value. |
| `(*Program).Run() Result<Model>` | Run until Quit and return the final model. A second call panics, even if the first is still running. Terminal/I/O failures and command panics return errors. |
| `(*Program).Send(message Msg) bool` | Thread-safe FIFO enqueue; works before Run, returns false after shutdown. |
| `(*Program).Quit() bool` | Thread-safe enqueue of QuitMsg. |

Keep a Program at a stable address and do not copy it after first use: it contains
a mutex. Keep it alive until all external Send callers have finished. The queue
is unbounded. FIFO order is enqueue order; concurrent effects may finish in any
order. QuitMsg is processed in that order and pending messages may be discarded.

`Options{}` uses stdin/stdout in raw mode, hides the cursor, and redraws from the
current line. `AltScreen: true` uses the alternate screen and restores the
previous screen on exit. `Headless: true` disables terminal input, size messages,
raw mode, View calls, and rendering, allowing command-only applications and tests
without a terminal. Headless takes precedence over AltScreen, Mouse, Paste,
Focus, and KeyboardEnhancements.

`Paste: true` enables bracketed paste (mode 2004): each paste arrives as one
`PasteMsg` holding the pasted bytes verbatim, including newlines and escape
characters, instead of a stream of keys. `Focus: true` enables focus reports
(mode 1004) as `FocusMsg`. `KeyboardEnhancements: true` pushes the kitty keyboard
protocol's "disambiguate" and "report alternate keys" flags, so terminals that support it report keys such
as `ctrl+i` (distinct from `tab`), `ctrl+shift+a`, and `esc` without the Escape
delay; other terminals ignore the request. Each mode is turned off on exit,
like mouse reporting.

`Mouse: true` enables SGR button, wheel, and drag reporting (terminal modes
1006 and 1002). Reporting is disabled on exit, including errors and ordinary
panic unwinding. Mouse reporting is off by default. Terminal support is required;
Windows requires a terminal that supplies SGR reports through VT input.

Only one terminal program may own a terminal at a time. Do not read stdin or
write stdout elsewhere while Run owns them. Use View for terminal output.
Terminal settings, cursor visibility (restored visible), the alternate screen,
and Windows output mode are restored on normal return, returned errors, and
ordinary Ocean panic unwinding from model methods. Model panics propagate.
SIGKILL, default OS signal termination, os.Exit, and native crashes bypass defers.
Command panics are recovered by the command runner and returned as Run errors.

Shutdown requests cancellation of outstanding commands, including nested Batch
children, and joins them before Run returns. Command defers run. Cancellation is
cooperative: arbitrary blocking native I/O may delay joins until the native call
returns. Terminal restoration happens before those joins. Commands should use
bounded I/O or application-specific cancellation; Run cannot forcibly interrupt
a blocking native read. Do not call threads.Return or Kill on the Run thread.

## Commands and async I/O

| API | Behavior |
| --- | --- |
| `NoCmd` or `zero(tui.Cmd)` | No effect. Return the function value, without calling it. |
| `Quit` | Command returning QuitMsg. |
| `Batch(commands ...Cmd) Cmd` | Execute child commands concurrently; deliver results as each finishes. |
| `Sequence(commands ...Cmd) Cmd` | Execute commands in order; a nested Batch finishes before the next command starts. |
| `Tick(nanoseconds int, message Msg) Cmd` | One-shot approximate timer using time units; negative durations panic. Schedule another in Update to repeat. |
| `Read(file os.File, count int) Cmd` | Read up to count bytes, returning ReadMsg or ErrorMsg; count must be positive. |
| `Write(file os.File, text string) Cmd` | Write all text, returning WriteMsg or ErrorMsg. |

Sequence enqueues results in order; it does not wait for Update to process a
result before starting the next effect. Empty composites are valid. NoCmd,
NoneMsg, and composite command control messages are never sent to Update.
The event loop polls approximately every 5ms; Tick uses time.Sleep and is
subject to native timer resolution and scheduling delays. Each ordinary effect uses a native thread. Batch is
unbounded; choose a bounded amount of work rather than creating thousands of
simultaneous threads.

Custom commands can perform I/O and return any application-defined message:

```ocean
func load(file os.File) tui.Cmd {
    return func() tui.Msg {
        result := file.Readchunk(4096);
        if (result == Result<[]i8>.error) return tui.ErrorMsg{result.(Result<[]i8>.error)};
        return tui.ReadMsg{Bytes: result.unwrap()};
    };
}
```

Open streams before Run and close them after Run returns. Give each stream one
reader/writer at a time, and do not use these helpers on the terminal's own
stdin/stdout. The existing os file registry and term saved-state registry do not
provide internal synchronization: concurrent opening/closing/registering streams
while Run uses the terminal is unsupported. Preopened, independent streams avoid
registry mutation. User-created threads and resources remain the caller's
responsibility. Normal I/O failures become ErrorMsg, not automatic termination.

## Messages and input

| Message | Fields and meaning |
| --- | --- |
| `KeyMsg` | `Key string`, `Text string`, `Alt bool`. Text contains one UTF-8 scalar for printable input; other keys have empty Text. |
| `MouseMsg` | `X int`, `Y int` are zero-based terminal cell coordinates; `Button string`, `Action string`, and `Shift`, `Alt`, `Ctrl bool` describe the event. |
| `WindowSizeMsg` | `Width int`, `Height int` in terminal cells; initially queued before Init results, then when dimensions change. |
| `PasteMsg` | `Text string`: one bracketed paste, verbatim (with `Options.Paste`). Input that ends mid-paste delivers what arrived. |
| `FocusMsg` | `Focused bool`: the terminal gained (`true`) or lost focus (with `Options.Focus`). |
| `ReadMsg` | `Bytes i8[]`, `End bool`; empty successful read reports End. A short nonempty read does not imply EOF. |
| `WriteMsg` | `Bytes int` successfully written. |
| `ErrorMsg` | `Error string` from an I/O command. |
| `EOFMsg` | Terminal input ended; input polling stops. Update decides whether to quit. |
| `QuitMsg` | Stops Run; not delivered to Update. |
| `NoneMsg` | Ignored. |

Key names are `rune`, `space`, `enter`, `tab`, `backspace`, `esc`, `up`, `down`,
`left`, `right`, `home`, `end`, `insert`, `delete`, `pgup`, `pgdown`, `shift+tab`,
`f1`–`f12`, and `ctrl+a`–`ctrl+z` (with enter/tab/backspace taking precedence).
NUL is `ctrl+space`; remaining control bytes use their numeric value, such as
`ctrl+28`. Keys reported with modifier parameters, such as xterm's `ESC[1;5A`
or the kitty protocol's `ESC[97;5u`, get `super+`, `ctrl+`, and `shift+`
prefixes in that order (`ctrl+up`, `ctrl+shift+a`, `shift+f5`, `ctrl+delete`);
Alt sets the Alt field instead of a prefix. Kitty-encoded text keys without
Ctrl or Super stay `rune` keys with their Text. With Shift, Text is the shifted
character the terminal reports (or the upper-case letter); when neither is
known, the key is `shift+rune` with the unshifted Text. Kitty keypad keys map to
the matching names: digits and operators are runes, and the navigation keys are
`left`, `right`, `up`, `down`, `home`, `end`, `pgup`, `pgdown`, `insert`, and
`delete`. Alt prefixes set Alt. Split UTF-8 and common CSI/SS3 key sequences are
buffered; a lone Escape waits about 30ms. Invalid UTF-8 yields replacement
characters. Unrecognized escape sequences produce `Key: "unknown"`.
Ctrl+C is a KeyMsg in raw mode; handle it explicitly to quit.

Mouse actions are `press`, `release`, `motion`, and `scroll`. Buttons are
`left`, `middle`, `right`, or `none`; scroll buttons are directions `up`, `down`,
`left`, or `right`. Motion is reported while a button is held. Coordinates refer
to the whole terminal, including for inline views; applications handle hit testing.
SGR reports are buffered across reads. Unsupported or malformed reports produce
an `unknown` key. Extra mouse buttons and legacy X10 reports are unsupported.

Sizing is polled approximately every 100ms, without installing signal handlers.
Alternate-screen views repaint only changed styled rows. Resizing forces a full
repaint; shorter rows and removed rows clear their stale content after painting.
Inline views repaint from their original anchor, also erasing stale content after
painting. Neither path clears the viewport before painting a replacement frame.
Each update is wrapped in synchronized output mode 2026 so terminals that support
it can display the frame atomically; other terminals still benefit from reduced
painting. Normal exit and error cleanup disable synchronized output.

Views redraw when changed or resized, clear stale content, translate newlines
to CRLF, and accept SGR color/style escapes. Other control characters are
filtered. The viewport clips excess lines and columns, reserving the last
column to avoid autowrap. Widths are estimated per scalar: combining marks,
zero-width characters, variation selectors, and skin-tone modifiers take no
columns; East Asian wide characters and emoji take two. Emoji joined with ZWJ
and regional-indicator flag pairs count as one two-column character; a ZWJ
joins only Extended_Pictographic characters, so it joins nothing between
letters. A skin-tone modifier attaches only to an Emoji_Modifier_Base and makes
a narrow base such as ✌ two columns wide; after any other character it is
drawn on its own. Other
grapheme clusters, and terminals that draw emoji differently, may still
disagree with the estimate.

## Platforms and tests

Uses the existing native term/threads platforms: Linux x86-64/AArch64/RISC-V64,
macOS x86-64/AArch64, and Windows x86-64/AArch64 with a VT-capable console.
Windows output VT mode is enabled and restored. Native threading makes Wasm
compilation fail. Linux PTY behavior is tested; real Windows/macOS execution
requires validation on those hosts.

Use the matching compiler with interface method dispatch and native threads:

```sh
OCEAN=/path/to/ocean python3 term/tui/tests/test_tui.py
```

The harness checks cached, warm-cache, and uncached builds; value/pointer model
dispatch; concurrent owned messages; batching/sequencing; async file I/O;
cancellation; command panics; and POSIX PTY input, resize, and terminal cleanup.
