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

- `Get(url string)`, `Head(url string)`, `Post(url, contentType, body string)`,
  and `PostForm(url string, data map[string][]string)` use a zero-value client
  and return `Result<Response>`.
- `NewRequest(method, url, body string) Result<Request>` accepts HTTP/HTTPS URLs
  (including bracketed IPv6 literals such as `http://[::1]:8080/path`).
  An empty method means GET. Request fields include `Method`, `URL`, `Header`,
  `Body`, `Cancel`, `Deadline`, `ResponseLimit`, `Proto`, `Host`, `RemoteAddr`,
  `Path`, `RawQuery`, and `TLS Optional<ConnectionState>`. Helper methods include
  `PathValue(name) Optional<string>`, `Query()`, `QueryValue(key) Optional<string>`,
  `FormValue(key) Optional<string>`, `Cookies()`, `Cookie(name) Optional<Cookie>`,
  `SetBasicAuth(user, pass)`, and `BasicAuth() Optional<BasicAuth>`.
- `NewRequestWithCancel(cancel *Cancellation, method, url, body string)` and
  `request.WithCancel(cancel)` attach a borrowed cancellation token.
- `Cancellation` has `Cancel()` and `Canceled()`. Its zero value works.
  Native tokens synchronize access across threads. Keep tokens at stable
  addresses, do not copy them after use, and keep them alive until every request
  and canceling thread finishes. Cancellation is permanent and idempotent; a
  token can cancel multiple requests. It is independent of threads.Kill.
- `Response` has `Status` (such as `200 OK`), `StatusCode`, `Header`, `Trailer`,
  `Body`, and `TLS Optional<ConnectionState>`, plus `Cookies()` and
  `Cookie(name) Optional<Cookie>`. Non-2xx statuses are normal responses.
- `Client` has `MaxResponseBytes`, `Timeout`, `TLSClientConfig`, `Transport`,
  `RedirectPolicy` (`RedirectPolicy.Follow` / `RedirectPolicy.NoFollow`),
  `MaxRedirects` (default 10), `CheckRedirect Optional<func(Request, []Response) Result<bool>>`,
  `Jar CookieJar` (`NewCookieJar()`), and `ProxyURL`.
- `Header`'s zero value supports `Set`, `Add`, `Get`, `Lookup` (`Optional<string>`),
  `Values`, and `Del`. Names are case insensitive.
- URL, query, cookie, and auth helpers: `PercentEncode`, `PercentDecode`,
  `QueryParse`, `QueryEncode`, `Base64Encode`, `Base64Decode`, `Cookie`,
  `SameSite` (`Default`, `Lax`, `Strict`, `None`), `ParseSetCookie`,
  `ParseCookies`, `SetCookie`, `CookieJar`, and `MemoryCookieJar` (`NewCookieJar()`).

## Server API

The server API follows Go's `net/http` design:

- `ResponseWriter` interface provides `Header() *Header`, `Write(data string) Result<int>`,
  and `WriteHeader(statusCode int)`. Calling `Write` without `WriteHeader` implicitly
  writes `StatusOK` (200). Live server writers also implement `Flusher` (`Flush() Result<bool>`)
  for chunked streaming / SSE responses.
- `Handler` interface provides `ServeHTTP(w ResponseWriter, r *Request)`.
- `HandlerFunc` (`type HandlerFunc func(ResponseWriter, *Request)`) adapts ordinary
  functions into `Handler` values (`fn -> http.HandlerFunc`).
- `ServeMux` (`NewServeMux()`) provides thread-safe longest-prefix routing with
  optional HTTP method prefixes (`"GET /items"`), host prefixes (`"api.example.com/v1"`),
  and named path wildcards (`"/users/{id}"`, `"/files/{path...}"`, accessed via
  `r.PathValue("id")`). Non-matching methods receive `405 Method Not Allowed` with
  an `Allow` header; unknown paths receive `404 Not Found`.
- `DefaultServeMux` is used when `Server.Handler` is `null`, with package-level
  `Handle(pattern, handler)` and `HandleFunc(pattern, fn)` helpers.
- Static files & middleware: `DetectContentType`, `ServeContent` (MIME, `ETag`/`If-None-Match`
  304, single `Range` 206), `ServeFile`, `FileServer`, `StripPrefix`, and `MaxBytesHandler`.
- Helper functions: `StatusText(code)`, `Error(w, message, code)`, `NotFound(w, r)`,
  `NotFoundHandler()`, `Redirect(w, r, url, code)`, and `RedirectHandler(url, code)`.
- Standard `Method*` and `Status*` constants.
- `Server` struct configures `Addr` (IPv4 or bracketed IPv6 such as `"[::1]:8080"`),
  `Handler`, `TLSConfig`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`,
  `MaxHeaderBytes` (default 64 KiB), `MaxBodyBytes` (default 16 MiB),
  `MaxConnections` (default 1024), and `ErrorLog Optional<func(string)>`.
  - `Listen() Result<string>` binds and returns the resolved address (useful with `:0`).
  - `Serve() Result<bool>` and `ServeTLS(certFile, keyFile) Result<bool>` accept and
    serve HTTP/1.1 (including keep-alive, chunked request/response bodies, and
    per-connection `Request.Cancel`) concurrently, recovering handler panics with
    `500 Internal Server Error`.
  - `ListenAndServe()` / `ListenAndServeTLS(certFile, keyFile)` and top-level
    `ListenAndServe(addr, handler)` / `ListenAndServeTLS(addr, certFile, keyFile, handler)`.
  - `Close()` stops accepting, releases the listener before returning, and signals
    active connections to stop.
  - `Shutdown(timeout int)` stops accepting, releases the listener, and waits up to
    `timeout` nanoseconds for active requests to finish (nonpositive `timeout <= 0`
    waits indefinitely). Closed servers return `ErrServerClosed`.
- Incoming server `Request` values populate `Method`, `URL`, `Path`, `RawQuery`,
  `Proto`, `Host`, `Header`, `Body`, `RemoteAddr`, `Cancel`, and (on HTTPS)
  `TLS Optional<ConnectionState>`.

## TLS, timeouts, and limits

`TLSConfig` configures both clients (`Client.TLSClientConfig`) and servers
(`Server.TLSConfig`):

- `RootCAFile`: PEM CA trust bundle for client verification.
- `ClientCAFile` / `ClientCAPEM`: PEM CA bundle (file path or in-memory PEM) for
  server-side client certificate verification (mTLS).
- `CertFile` / `KeyFile` and `CertPEM` / `KeyPEM`: PEM certificate and private key
  (file paths or in-memory PEM strings for servers; file paths for client mTLS on
  OpenSSL-compatible libcurl TLS backends). Separate PEM client identities are not
  supported by Schannel or SecureTransport libcurl builds and return an explicit
  error before connecting.
- `ServerName`: overrides TLS SNI and hostname verification on client connections.
- `InsecureSkipVerify`: disables client certificate chain and hostname verification
  when explicitly set to `true` (default `false`).
- `MinVersion` / `MaxVersion`: `TLSVersion.Default`, `TLSVersion.TLS12`, or
  `TLSVersion.TLS13`; defaults to TLS 1.2 or newer.
- `ClientAuth`: `ClientAuth.None`, `ClientAuth.VerifyIfGiven`, or
  `ClientAuth.RequireAndVerify` (mTLS).

Native clients use libcurl's TLS backend (with the Windows OS trust store on
libcurl 7.71+ when no `RootCAFile` is set). Dynamic builds load OpenSSL
(`libssl`) at runtime so no extra link flags are required; static builds
(`ocean build --static`) bind OpenSSL 3.0+ directly at link time via `pkg-config
--static --libs openssl` (or user-supplied link inputs) to avoid `dlopen` in
statically linked executables. TLS settings apply to the built-in native
transport/server; custom transports configure their own.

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
Paths must already be percent escaped; URL fragments are removed. Ambient
environment proxies are disabled unless `Client.ProxyURL` is set. HTTP/2,
HTTP/3, compression, and client connection pooling are not implemented.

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

The Wasm host must also provide Ocean's usual C-runtime imports,
`env.ocean_time_monotonic_ns() -> i64` (a JavaScript BigInt), and
`env.ocean_time_now_ns() -> i64` (wall-clock Unix nanoseconds as a JavaScript
BigInt, e.g. `BigInt(Date.now()) * 1000000n`, used by cookie expiration).
Programs using Client.Do generally import the monotonic clock even when Timeout
is zero, because the deadline machinery references it. Use a monotonic clock for
`ocean_time_monotonic_ns`, not wall-clock time. A browser host may derive
monotonic nanoseconds from performance.now().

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
