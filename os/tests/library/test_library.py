"""Link two Ocean libraries into one C program and check os.Args, threads and
sync in each (POSIX)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
fixture = Path(__file__).resolve().parent
stdlib = fixture.parents[2]
clang = os.environ.get("OCEAN_CLANG") or "clang"
env = dict(os.environ, OCEAN_SRC=str(stdlib))

with tempfile.TemporaryDirectory(prefix="ocean-library-") as temp:
    root = Path(temp)
    for name in ("first", "second"):
        # Copy each library out of the standard-library tree into its own
        # module: --header leaves standard packages out of the header.
        module = root / name
        shutil.copytree(fixture / name, module)
        (module / "ocean.mod").write_text(f"module example.com/{name}\n")
        subprocess.run(
            [str(compiler), "build", "-o", str(root / f"{name}.o"), "--header", str(root / f"{name}.h"), str(module)],
            env=env, check=True, timeout=300,
        )
    host = root / "host"
    subprocess.run(
        [clang, str(fixture / "host.c"), "-I", str(root), str(root / "first.o"), str(root / "second.o"),
         "-o", str(host), "-pthread", "-lffi", "-lm"],
        check=True, timeout=120,
    )
    result = subprocess.run([str(host), "one", "two words", ""], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and result.stdout.strip() == "ok", (result.returncode, result.stdout, result.stderr)
print("Two Ocean libraries share one C program")
