# net/http

Go-inspired HTTP/1.1 and HTTPS clients and servers with full TLS 1.2/1.3
support, mutual TLS, deadlines, and cancellation. Bodies are owned strings;
errors use Ocean `Result<T>`.

```ocean
import "net/http";
import "time";

// Client
client: http.Client;
client.Timeout = 5 * time.Second;
response := client.Get("https://example.com/status").unwrap();

// Server (Go-style API)
mux := http.NewServeMux();
mux.HandleFunc("GET /hello", func(w http.ResponseWriter, r *http.Request) {
    w.Header().Set("Content-Type", "text/plain");
    w.Write("hello world");
});
http.ListenAndServe(":8080", mux);
// Or HTTPS:
http.ListenAndServeTLS(":8443", "server.pem", "server.key", mux);
```

## API

- `Get(url string)` and `Post(url, contentType, body string)` use a zero-value
  client and return `Result<Response>`.
- `NewRequest(method, url, body string) Result<Request>` accepts HTTP/HTTPS URLs.
  An empty method means GET. Request fields are Method, URL, Header, Body,
  Cancel, Deadline, and ResponseLimit. The latter two are populated by Do for
  transports: absolute monotonic nanoseconds (0 means none), and a byte budget.
  A positive preexisting request Deadline is combined with the client deadline
  by choosing the earlier one.
- `NewRequestWithCancel(cancel *Cancellation, method, url, body string)` and
  `request.WithCancel(cancel)` attach a borrowed cancellation token.
- `Cancellation` has `Cancel()` and `Canceled()`. Its zero value works.
  Native tokens synchronize access across threads. Keep tokens at stable
  addresses, do not copy them after use, and keep them alive until every request
  and canceling thread finishes. Cancellation is permanent and idempotent; a
  token can cancel multiple requests. It is independent of threads.Kill.
- Response has Status (such as `200 OK`), StatusCode, Header, and Body fields.
  Non-2xx statuses are normal responses. Body.Close is not needed.
- Client has MaxResponseBytes, Timeout, TLSClientConfig, and Transport fields.
  Its Do/Get/Post methods return `Result<Response>`.
- Header's zero value supports Set, Add, Get, Values, and Del. Names are case
  insensitive. Get returns the first value or an empty string. Values returns
  an independent array; missing names return an empty array.

## Server API

The server API follows Go's `net/http` design:

- `ResponseWriter` interface provides `Header() *Header`, `Write(data string) Result<int>`,
  and `WriteHeader(statusCode int)`. Calling `Write` without `WriteHeader` implicitly
  writes `StatusOK` (200).
- `Handler` interface provides `ServeHTTP(w ResponseWriter, r *Request)`.
- `HandlerFunc` (`type HandlerFunc func(ResponseWriter, *Request)`) adapts ordinary
  functions into `Handler` values (`fn -> http.HandlerFunc`).
- `ServeMux` (`NewServeMux()`) provides thread-safe longest-prefix routing with
  optional HTTP method prefixes (such as `"GET /items"` and `"POST /items"`, with
  `"GET"` also matching `"HEAD"`). Non-matching methods receive `405 Method Not Allowed`
  with an `Allow` header; unknown paths receive `404 Not Found`.
- `DefaultServeMux` is used when `Server.Handler` is `null`, with package-level
  `Handle(pattern, handler)` and `HandleFunc(pattern, fn)` helpers.
- Helper functions: `StatusText(code)`, `Error(w, message, code)`, `NotFound(w, r)`,
  `NotFoundHandler()`, `Redirect(w, r, url, code)`, and `RedirectHandler(url, code)`.
- Standard `Method*` and `Status*` constants (e.g. `MethodGet`, `StatusOK`,
  `StatusNotFound`, `StatusMethodNotAllowed`, `StatusInternalServerError`).
- `Server` struct configures `Addr`, `Handler`, `TLSConfig`, `ReadTimeout`,
  `WriteTimeout`, `IdleTimeout`, `MaxHeaderBytes` (default 64 KiB), and
  `MaxBodyBytes` (default 16 MiB).
  - `Listen() Result<string>` binds and returns the resolved address (useful with `:0`).
  - `Serve() Result<bool>` and `ServeTLS(certFile, keyFile) Result<bool>` accept and
    serve HTTP/1.1 (including keep-alive and chunked request bodies) concurrently,
    recovering handler panics with `500 Internal Server Error`.
  - `ListenAndServe()` / `ListenAndServeTLS(certFile, keyFile)` and top-level
    `ListenAndServe(addr, handler)` / `ListenAndServeTLS(addr, certFile, keyFile, handler)`.
  - `Close()` immediately stops accepting and signals active connections to stop.
  - `Shutdown(timeout int)` stops accepting and waits up to `timeout` nanoseconds
    for active requests to finish. Closed servers return `ErrServerClosed`.
- Incoming server `Request` values populate `Method`, `URL`, `Path`, `RawQuery`,
  `Proto`, `Host`, `Header`, `Body`, `RemoteAddr`, and (on HTTPS) `TLS *ConnectionState`.

## TLS, timeouts, and limits

`TLSConfig` configures both clients (`Client.TLSClientConfig`) and servers
(`Server.TLSConfig`):

- `RootCAFile`: PEM CA trust bundle for client verification.
- `ClientCAFile`: PEM CA bundle for server-side client certificate verification (mTLS).
- `CertFile` / `KeyFile`: PEM certificate and private key (client identity for mTLS
  on OpenSSL-compatible libcurl TLS backends, or server certificate/key when not
  passed directly to `ListenAndServeTLS`/`ServeTLS`). Separate PEM client identities
  are not supported by Schannel or SecureTransport libcurl builds and return an
  explicit error before connecting.
- `ServerName`: overrides TLS SNI and hostname verification on client connections.
- `InsecureSkipVerify`: disables client certificate chain and hostname verification
  when explicitly set to `true` (default `false`).
- `MinVersion` / `MaxVersion`: optional `VersionTLS12` (`0x0303`) or `VersionTLS13`
  (`0x0304`); defaults to TLS 1.2 or newer.
- `RequireClientCert`: requires and verifies a client certificate on TLS servers (mTLS).

Native clients use libcurl's TLS backend (with the Windows OS trust store on
libcurl 7.71+ when no `RootCAFile` is set). Native TLS servers dynamically load
OpenSSL (`libssl`) at runtime so no extra link flags are required. TLS settings
apply to the built-in native transport/server; custom transports configure their own.

Timeout is a nonnegative nanosecond budget; use `time.Second` and
`time.Millisecond`. Zero means no deadline. A negative Timeout panics.
An elapsed deadline returns an error. The budget spans request preparation, DNS,
TCP connect, TLS handshake, upload, and response reading. Polling checks deadlines
and cancellation at intervals of at most 10 ms. Upload retries borrow chunks
of at most 64 KiB from the existing body buffer without copying the unsent body.
Headers and body are sent separately, avoiding a full-body string concatenation
before the transport can observe interruption.
Timing remains subject to OS scheduling, clock
resolution, and libcurl operations. There are no detached per-request worker
threads. Handles are removed and cleaned up on every return path. Cancellation
and timeout errors are `http: request canceled` and `http: timeout exceeded`.

MaxResponseBytes limits the complete received HTTP wire response, including
headers and chunk framing; nonpositive values select the default 16 MiB budget.
Headers and trailers have 64 KiB limits. Framed responses finish once their body
is complete, without waiting for connection close. Close-delimited bodies still
need EOF. Invalid framing, duplicate transfer encodings, conflicting lengths,
truncated bodies, and oversized responses return errors.

Supports DNS/IPv4 hosts, explicit ports, GET/POST/custom methods, binary request
and response strings, chunked responses/trailers, HEAD, no-body statuses, and up
to 16 informational responses. Host, Connection, Content-Length, and
Transfer-Encoding request headers are client-controlled; overrides are errors.
Paths must already be percent escaped; URL fragments are removed. Proxies from
ambient environment variables are explicitly disabled. Redirects, IPv6 URL
literals, cookies, compression, and client connection pooling are not
implemented.

## Platforms and dependencies

The same libcurl transport supports the seven native Ocean targets: Linux
x86-64/AArch64/RISC-V64, macOS x86-64/AArch64, and Windows x86-64/AArch64. It uses
libcurl's socket/TLS implementation instead of platform-specific sockaddr layouts
or Unix file descriptors. C long options account for Windows's 32-bit long;
size_t and pointers are 64-bit on all seven native targets.

Native applications need libcurl 7.68+ built with TLS and asynchronous DNS, an
appropriate CA trust store, and the matching libcurl development/import library.
Ocean automatically links `-lcurl` and caches the resulting executable.
libffi and the native threading runtime
are also required by the existing Ocean ABI and synchronization implementation.
For example, install libcurl4-openssl-dev on Debian/Ubuntu, curl on Homebrew, or
the target-matching curl package in MSYS2 CLANG64/CLANGARM64. Ensure Clang can find
the library and the OS loader can find its shared library/DLL and dependencies.
Static builds need `pkg-config` and libcurl's static transitive libraries.
Set `PKG_CONFIG_LIBDIR` to the target's package metadata for cross builds.

Native and WebAssembly source files use `@target(native)` and `@target(wasm)` on
their `package` declarations so the compiler selects the matching files before
import resolution.

## JavaScript/WebAssembly

The HTTP API also compiles with `OCOS=js OCARCH=wasm`. Native libcurl and sync
implementations are excluded. There is no built-in synchronous browser Fetch
implementation: JavaScript Fetch is asynchronous, and Ocean's Do is synchronous.

Supply `Client.Transport` with an implementation of:

```ocean
interface RoundTripper {
    func RoundTrip(request Request) Result<Response>;
}
```

The host transport owns network I/O and TLS verification. It must honor the
request Deadline, cancellation token, and ResponseLimit. Do checks cancellation
and deadlines before and after delegation and enforces the returned body limit;
it cannot interrupt a custom transport that blocks without cooperating. Browser
CORS, forbidden headers, trust policy, Fetch/worker/suspension integration, and
AbortController wiring belong to the host adapter. Wasm Cancellation is a
single-threaded flag; in-flight cancellation requires an appropriate host
execution model. Without a transport, requests return the explicit error
`http: WebAssembly requires a host-supplied RoundTripper`.

The Wasm host must also provide Ocean's usual C-runtime imports and
`env.ocean_time_monotonic_ns() -> i64` (a JavaScript BigInt). Programs using
Client.Do generally import this clock even when Timeout is zero, because the
deadline machinery references it. Use a monotonic clock, not wall-clock time. A browser
host may derive nanoseconds from performance.now().

## Validation

```sh
ocean test net/http time --notty
python3 net/http/tests/integration.py /path/to/ocean
python3 net/http/tests/linking.py /path/to/ocean
python3 net/http/tests/wasm.py /path/to/ocean
python3 net/http/tests/assembly.py /path/to/ocean /path/to/clang
```

All library behavior assertions are native Ocean tests in *_native_test.oc,
including the TLS, timeout, cancellation, upload, and concurrency tests.
Without fixtures, those network tests are reported as skipped. The Python
launcher only creates OpenSSL certificates and local loopback server fixtures,
sets fixture addresses in the environment, and invokes ocean test net/http.
It never calls an external service or generates replacement Ocean test programs. The Wasm test compiles
cold/hot/uncached modules and runs a custom host-transport smoke test in Node;
its minimal allocator shim is test-only, not a production runtime/Fetch adapter.
The assembly test checks all seven clock variants at -O0/-O2. The CI workflow
covers each native target plus Wasm; foreign execution requires those CI runners.

Linux x86-64/AArch64 and JavaScript/Wasm CI use Clang/LLD 23. RISC-V uses
Ubuntu 26.04's Clang 21. The linking harness accepts
`OCEAN_HTTP_BUILD_TIMEOUT` in seconds (default 120, CI uses 900 under QEMU);
this compile budget does not change HTTP request deadlines. Subprocess output
is decoded as UTF-8 on every host.
