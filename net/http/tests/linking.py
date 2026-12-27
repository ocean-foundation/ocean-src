"""Verify libcurl dependencies in cold, cached and uncached executable builds."""
from pathlib import Path
import os
import selectors
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request

compiler = Path(sys.argv[1]).resolve()
stdlib = Path(__file__).resolve().parents[3]
build_timeout = int(os.environ.get('OCEAN_HTTP_BUILD_TIMEOUT', '120'))
assert 1 <= build_timeout <= 3600
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
with tempfile.TemporaryDirectory(prefix='ocean-http-link-') as directory:
    root = Path(directory)
    source = root/'main.oc'
    source.write_text('''package main;
import "net/http";
func main() int {
    client: http.Client;
    result := client.Get("http://localhost:0");
    if (!result.hasError()) return 1;
    return 0;
}
''')
    binary = root/('program.exe' if os.name == 'nt' else 'program')
    env = dict(os.environ, OCEAN_SRC=str(stdlib), OCEAN_BUILD_CACHE=str(root/'cache'))
    def run(*args):
        timeout = build_timeout if Path(args[0]) == compiler else 30
        print('START linking:', *map(str, args), 'timeout=', timeout, flush=True)
        started = time.monotonic()
        try:
            p = subprocess.run([str(a) for a in args], env=env, capture_output=True, text=True,encoding="utf-8", timeout=timeout)
        except subprocess.TimeoutExpired as error:
            print('TIMED OUT linking:', args, 'stdout=', error.stdout, 'stderr=', error.stderr, flush=True)
            raise
        print('DONE linking:', args[0], 'exit=', p.returncode, 'elapsed=', round(time.monotonic()-started, 2), flush=True)
        assert p.returncode == 0, (args,p.stdout,p.stderr)
        return p.stdout

    def links_curl():
        if sys.platform == 'darwin':
            imports = run('otool', '-L', binary)
        elif os.name == 'nt':
            imports = run('llvm-objdump', '-p', binary)
        else:
            imports = run('readelf', '-d', binary)
        return 'libcurl' in imports.lower()

    for _ in range(2):
        run(compiler, 'build', source, '-o', binary)
        run(binary)
        assert links_curl()
        binary.unlink()
    run(compiler, 'check', source)
    run(compiler, 'build', stdlib/'net/http', '-o', root/'http.o')
    env['OCEAN_BUILD_CACHE']='off'
    run(compiler, 'build', source, '-o', binary)
    run(binary)
    assert links_curl()
    source.write_text('package main; func main() int { return 0; }')
    env['OCEAN_BUILD_CACHE']=str(root/'plain-cache')
    for _ in range(2):
        run(compiler, 'build', source, '-o', binary)
        run(binary)
        assert not links_curl()
        binary.unlink()

    # On Linux hosts with static OpenSSL archives (such as Ubuntu CI), verify
    # that `ocean build --static` links OpenSSL directly without dlopen and
    # serves HTTPS cleanly.
    if sys.platform.startswith('linux') and shutil.which('pkg-config'):
        pc = subprocess.run(['pkg-config', '--variable=libdir', 'openssl'], capture_output=True, text=True)
        libdir = Path(pc.stdout.strip()) if pc.returncode == 0 and pc.stdout.strip() else None
        if libdir and (libdir / 'libssl.a').is_file() and (libdir / 'libcrypto.a').is_file():
            cert = root / 'static-cert.pem'
            key = root / 'static-key.pem'
            run('openssl', 'req', '-x509', '-newkey', 'rsa:2048',
                '-keyout', key, '-out', cert, '-days', '1', '-nodes',
                '-subj', '/CN=127.0.0.1',
                '-addext', 'subjectAltName=IP:127.0.0.1,DNS:localhost')
            source.write_text(f'''package main;
import "io";
import "net/http";
func main() int {{
    mux := http.NewServeMux();
    mux.HandleFunc("GET /ping", func(w http.ResponseWriter, r *http.Request) {{
        _ = w.Write("pong-static");
    }});
    srv := new(http.Server);
    srv.Addr = "127.0.0.1:0";
    srv.Handler = mux;
    addrRes := srv.Listen();
    if (addrRes.hasError()) return 1;
    io.Println("READY ", addrRes.unwrap());
    _ = srv.ServeTLS("{cert}", "{key}");
    return 0;
}}
''')
            static_bin = root / 'static-tls-server'
            run(compiler, 'build', '--static', source, '-o', static_bin)
            dyn = run('readelf', '-d', static_bin)
            assert 'There is no dynamic section' in dyn, dyn
            proc = subprocess.Popen([str(static_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                sel = selectors.DefaultSelector()
                sel.register(proc.stdout, selectors.EVENT_READ)
                ready = ''
                deadline = time.monotonic() + 15.0
                while time.monotonic() < deadline:
                    remaining = max(0.0, deadline - time.monotonic())
                    if sel.select(timeout=remaining):
                        ready = proc.stdout.readline().strip()
                        break
                sel.close()
                if not ready.startswith('READY '):
                    proc.terminate()
                    try:
                        _, err = proc.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        _, err = proc.communicate()
                    raise AssertionError((ready, err))
                addr = ready.split(' ', 1)[1]
                ctx = ssl.create_default_context(cafile=str(cert))
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({}),
                    urllib.request.HTTPSHandler(context=ctx),
                )
                with opener.open(f'https://{addr}/ping', timeout=5) as resp:
                    assert resp.status == 200 and resp.read().decode('utf-8') == 'pong-static'
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()
            print('Static HTTPS server linking and execution passed.')
print('HTTP cold, hot and uncached linking passed. Unrelated programs do not link libcurl.')
