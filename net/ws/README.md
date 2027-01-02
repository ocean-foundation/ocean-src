# net/ws

Async-native WebSocket client and server library for Ocean implementing
**RFC 6455** (The WebSocket Protocol), **RFC 7692** (`permessage-deflate`
compression), and **RFC 8441** (Bootstrapping WebSockets with HTTP/2), with
first-class integration into `net/http`.

## Quick Start

### Server (`net/http` Router + `ws.Upgrade`)

```ocean
import "net/http";
import "net/ws";

async func echo(req *http.Request) http.Response {
    return ws.Upgrade(req, ws.UpgradeOptions{}, async func(conn *ws.Conn) {
        for (;;) {
            res := conn.ReadMessage().await();
            if (res.hasError()) break;
            match (res.unwrap()) {
                ws.Message.Text(s) => { _ = conn.WriteText(s).await(); }
                ws.Message.Binary(b) => { _ = conn.WriteBinary(b).await(); }
                ws.Message.Close(_, _) => { break; }
                _ => {}
            }
        }
    });
}

func main() {
    router := http.NewRouter().Get("/ws", echo);
    _ = http.ListenAndServe(":8080", router).await();
}
```

### Client (`ws.Dial` / `ws.DialWith`)

```ocean
import "net/ws";

async func run() {
    conn := ws.Dial("wss://echo.example.com/ws").await().unwrap();

    _ = conn.WriteText("hello").await();
    msg := conn.ReadMessage().await().unwrap();
    _ = msg;
    _ = conn.Close(ws.CloseNormalClosure, "bye").await();
    conn.Free();
}
```

## Features

- **Tagged `enum Message`**: `Text(string)`, `Binary([]i8)`, `Ping([]i8)`,
  `Pong([]i8)`, and `Close(int, string)`.
- **Full RFC 6455 Compliance**:
  - Handshake validation (`GET`, `HTTP/1.1`, `Connection: Upgrade`,
    `Upgrade: websocket`, `Sec-WebSocket-Version: 13`, 16-byte base64
    `Sec-WebSocket-Key`, pure-Ocean SHA-1 `Sec-WebSocket-Accept`).
  - Strict framing validation (minimal 7/16/64-bit length encoding, MSB=0 on
    64-bit lengths, RSV bits, masking direction enforcement, control frame
    limits, `MaxFrameBytes` & `MaxMessageBytes` enforcement -> `1009`).
  - Arbitrary fragmentation reassembly with interleaved control frames.
  - Strict UTF-8 validation on Text messages and Close reasons (`1007`).
  - Automatic Pong replies to Ping frames (default on; opt out with
    `DisableAutoPong: true`).
  - 64-bit word-aligned XOR masking with OS CSPRNG (`getrandom`,
    `arc4random_buf`, `BCryptGenRandom`).
  - Full-duplex serialized writes via an async write lock so concurrent writers
    never interleave frame bytes on the wire.
- **Same-Origin Protection by Default (RFC 6455 §10.2)**:
  - Requests without an `Origin` header (non-browser clients) are allowed.
  - Requests with an `Origin` header must match the request `Host` unless
    permitted by `UpgradeOptions.AllowedOrigins` (which supports `"*"`) or a
    custom `UpgradeOptions.CheckOrigin` callback.
- **Compression (`permessage-deflate`, RFC 7692)**:
  - Pure-Ocean RFC 1951 raw DEFLATE compressor and decompressor (zero extra C
    link dependencies).
  - Supports context takeover and `server_no_context_takeover` /
    `client_no_context_takeover` plus `server_max_window_bits` /
    `client_max_window_bits`.
  - Enforces `MaxMessageBytes` during decompression to protect against
    decompression bombs.
- **HTTP/2 WebSockets (RFC 8441)**:
  - Client: set `DialOptions.HTTP2 = true` for Extended CONNECT over ALPN `"h2"`
    (`wss://`) or prior-knowledge `h2c` (`ws://`).
  - Server: `ws.AcceptHTTP2`, `ws.AcceptHTTP2TLS`, `ws.ListenAndServeHTTP2`, and
    `ws.ListenAndServeHTTP2TLS` advertise `SETTINGS_ENABLE_CONNECT_PROTOCOL=1`
    and multiplex concurrent WebSocket streams over a single HTTP/2 connection.
- **Standalone TCP Server**: `ws.Accept(stream, opts)` accepts WebSocket
  upgrades directly on a `net.TcpStream` without `http.Server`.
- **WebAssembly**: Compiles cleanly with `--target=wasm32-unknown-unknown`
  (native transport entry points return `ErrUnsupportedWasm`).

## Validation

```sh
ocean test net/ws --notty
ocean check --target=wasm32-unknown-unknown net/ws
```
