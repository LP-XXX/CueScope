"""Create a one-use, loopback-only TLS identity for the release smoke test."""
from __future__ import annotations

import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def qq_tls_fixture():
    openssl = shutil.which("openssl")
    git = shutil.which("git")
    if not openssl and git:
        openssl = next((str(p / "usr/bin/openssl.exe") for p in Path(git).resolve().parents
                        if (p / "usr/bin/openssl.exe").is_file()), None)
    if not openssl:
        raise RuntimeError("The release WSS smoke test needs the OpenSSL CLI (e.g. Git for Windows)")
    with TemporaryDirectory(prefix="cuescope-wss-") as temporary:
        folder = Path(temporary)
        (folder / "req.cnf").write_text("[req]\ndistinguished_name=dn\n[dn]\n", encoding="ascii")
        def run(*args):
            subprocess.run([openssl, *args], cwd=folder, check=True, timeout=20,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        # No roots are installed. Both private keys live only in this temporary directory.
        run("req", "-config", "req.cnf", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-sha256",
            "-subj", "/CN=CueScope test root", "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-out", "root.pem", "-keyout", "root.key")
        run("req", "-config", "req.cnf", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost",
            "-out", "server.csr", "-keyout", "server.key")
        (folder / "server.ext").write_text(
            "basicConstraints=CA:FALSE\nsubjectAltName=IP:127.0.0.1,DNS:localhost\n"
            "keyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n", encoding="ascii")
        run("x509", "-req", "-in", "server.csr", "-CA", "root.pem", "-CAkey", "root.key",
            "-CAcreateserial", "-days", "1", "-sha256", "-extfile", "server.ext", "-out", "server.pem")
        yield folder


def smoke_with_wss(exe: Path, report: Path, *, cwd: Path, env=None):
    with qq_tls_fixture() as fixture:
        subprocess.run([exe, "--self-check", "--report", report, "--qq-wss-fixture", fixture],
                       cwd=cwd, env=env, check=True, timeout=120)
