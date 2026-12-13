# testing

## Unit tests

Run `ocean test [location]` to compile and execute a package's tests. A location
is a directory or an Ocean file selecting its containing package; it defaults to
`.`. Test source filenames must end in `_test.oc`. Normal `build`, `run`, and
`check` commands always ignore these files, including those in dependencies.
Test sources are never linked into a normal executable or library object.

Tests are top-level functions marked `@test` in `_test.oc` files, with exactly one
`*testing.T` parameter and no results, type parameters, or variadic parameters:

```ocean
// arithmetic_test.oc
package arithmetic;
import "testing";

@test
func TestAnswer(t *testing.T) {
    if (privateAnswer() != 42) t.Fatal("wrong answer");
    t.Run("positive", func(t *testing.T) {
        if (Add(2, 3) != 5) t.Errorf("Add(2, 3): wanted {}, got {}", 5, Add(2, 3));
    });
}
```

Same-package test files share private declarations with the package. Files
with `package arithmetic_test;` form a separate external test package in the
same directory. They must import the package under test and can access only its
exported declarations. Both kinds run in one temporary test executable. A
production `main` function is preserved for normal builds and replaced by the
generated test entry point only in test builds. Imported packages' tests do not
run as part of the target package's suite.

`testing.T` supports `Run(name, callback) bool`, `Parallel()`,
`Error`, `Errorf`, `Fatal`,
`Fatalf`, `Fail`, `FailNow`, `Failed`, `Log`, `Logf`, `Skip`, `Skipf`, `SkipNow`,
`Skipped`, `Name`, `Cleanup`, and `Helper`. Format methods use Ocean's `{}`
format placeholders. `Error` marks failure and continues; `Fatal` stops the
current test, runs its defers and cleanup callbacks, and lets other tests run.
`Run` waits until its subtest finishes or pauses; failures propagate to the parent. `Cleanup` callbacks run in reverse order, including after fatal errors
and panics. A panic fails the current test; subsequent tests continue. `Helper`
is accepted for compatibility; test messages don't report source locations yet,
so it has nothing to adjust. Do not call fatal/skip methods from a thread
created by the test; they terminate their calling thread.

## Benchmarks

`testing.Benchmark(f)` measures `f`, a `func(b *testing.B)` that runs the code
under test `b.N` times. The runner calls `f` with growing `N` until one round
takes `testing.DefaultBenchmarkTime` (one second, in nanoseconds), then returns
that round as a `BenchmarkResult` with `N`, `T` (nanoseconds), and `Bytes`.
`BenchmarkFor(target, f)` uses its own target; a target of zero runs once.
Inside a test, `t.Benchmark(name, f)` does the same and logs the result:

```ocean
@test
func TestJoinSpeed(t *testing.T) {
    parts := []string{"a", "b", "c"};
    t.Benchmark("Join", func(b *testing.B) {
        for (i := 0; i < b.N; i++) strings.Join(parts, ",");
    });
}
```

`B` has `N`, `StartTimer()`, `StopTimer()`, `ResetTimer()` (discard setup time),
`Elapsed()`, and `SetBytes(n)` (bytes per iteration, reported as MB/s). The
timer is running when `f` starts. `BenchmarkResult` has `NsPerOp()`,
`MBPerSec()`, and `String()`, which formats iterations, ns/op, and MB/s.
Closures passed to `Benchmark` receive copies of captured variables, so update
outer state through a pointer. `ocean test` does not yet discover
`Benchmark*` functions or take a `-bench` flag; call these functions from a
test instead. Benchmarks share the test's worker slot and count toward the
test timeout.

## Scheduling

Each package first runs its top-level `@test` functions serially. Calling
`t.Parallel()` pauses the calling test and releases its execution slot so the
next serial test can start. Once that package's serial phase finishes, its
paused tests resume, sharing the command-wide worker budget with other packages.
Packages run concurrently, rather than one after another.

The default budget is 16 active test workers across all selected packages.
`-t N` sets this shared limit; `--single-threaded` sets it to one. Parallel still
pauses and resumes with a limit of one, but does not bypass the limit. Paused
tests retain parked native threads for their stacks; only actively executing
tests occupy shared worker slots.

`t.Run(name, callback) bool` runs a subtest until it finishes or calls Parallel.
A parallel subtest resumes after its parent body returns. The parent releases
its slot while waiting for children, then runs Cleanup callbacks after all
children finish. Child failures propagate to the parent. Ordinary defers run as
the body exits; use Cleanup for resources needed by parallel children. Parallel
must be called on the test's own thread, at most once, and before cleanup.
The earlier `Parallel(name, callback)` API is removed.

```ocean
@test
func TestConcurrent(t *testing.T) {
    t.Parallel(); // pause here until this package's serial phase ends
    // This body now shares the command-wide worker pool.
}
@test
func TestCases(t *testing.T) {
    t.Run("first", func(t *testing.T) {
        t.Parallel(); // resumes after TestCases' body returns
    });
}
```

Interactive terminals show a live [tang](https://github.com/ansel1/tang)-style
TUI implemented in Ocean with `term/tui`. It updates running and completed tests,
nested subtests, live output, status counts (▶ / ⏸ / ✓ / ✗ / ∅ / ∑), and elapsed
time. The frontend handles terminal resizing; use ↑/↓ or Page Up/Page Down to
scroll, `f` or End to follow recent tests, and `q` or Ctrl+C to stop the suite.
After execution, the live view is cleared and the final report is printed.

The TUI requires terminal stdin/stdout and a TERM other than `dumb`.
`--notty` (also `-notty` or `--no-tui`) disables it. `--json` and redirected
output always use their noninteractive formats. `NO_COLOR` and `--no-color`
disable colors while retaining live progress and terminal redraw controls.
The frontend is shipped in `testing/internal/display` and uses `term/tui` from
the selected standard library. It is compiled and cached separately from the
test executable. If the frontend is unavailable, the final report still works.
While the TUI owns keyboard input, tests receive EOF on stdin; use `--notty`
for tests that need stdin. Test stdout/stderr remain captured in all modes.

The final report follows [tang](https://github.com/ansel1/tang)'s static
Messages/Summary format: nested failure and skip details, aligned package and
suite counts under ✓ / ✗ / ∅ / ∑ / ⏱ headers, and elapsed durations. Passing
details are hidden unless requested. `NO_COLOR` (including an empty value) or
`--no-color` disables automatic terminal color. Redirected output and report
files are plain text. The report counts both tests and subtests, as tang does.

```sh
ocean test .
ocean test . -v                         # include passed tests in the final report
ocean test . --notty                    # disable the live TUI
ocean test . -t 4                       # four shared test workers
ocean test . --single-threaded          # one shared test worker
ocean test . --json                     # JSON events on stdout
ocean test . --outfile results.txt      # save the plain report too
ocean test . --jsonfile results.jsonl    # save JSON events too
ocean test . --json --outfile results.txt --jsonfile results.jsonl
ocean test . --timeout 30s               # default 10m; 0 disables timeout
NO_COLOR=1 ocean test .
```

`-o` aliases `--outfile`; `-json`, `-outfile`, and `-jsonfile` spellings also
work. `--hide-skipped` omits skipped-test details while retaining their counts.
Timeout durations accept `ms`, `s`, `m`, or a number of seconds. A timed-out or
abnormally terminated test process fails the suite. The command exits zero for
success (including an empty suite), nonzero for a failed test, compilation,
report writing, timeout, or abnormal process exit. Runtime execution preserves
the caller's working directory and captures stdout/stderr. The private test
executable is removed when the command finishes.

JSON output consists of one event per line with `Time`, `Action`, `Package`,
`Elapsed` (seconds), and optional `Test` and `Output` fields. Actions include
`start`, `run`, `output`, `pass`, `fail`, and `skip`; slash-separated test names
identify nested subtests. `pause` and `cont` events mark parallel suspension and
resumption. Package completion reflects the actual process exit.
Arbitrary stdout/stderr becomes package-level `output` events, so it cannot
corrupt the JSON stream. `t.Log`/error messages are associated with their test.
The event shape can also be consumed by tang. Tests currently require a native
host target and the matching `testing`, `threads`, and `sync` library sources.
Test binaries are compiled separately without using normal package object cache
entries. Pass several package locations to run multiple suites, or use ./... and engine/... to discover packages recursively (including the base directory when it contains Ocean source). Overlapping selections run once. Packages run concurrently and share the configured worker budget. In multi-package mode the live TUI and JSON events identify packages by their module-qualified paths; functions and subtests remain grouped under their package. --outfile and --jsonfile retain results across all selected suites.
