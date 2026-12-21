"""Check development CA lifecycle without using the operator's key material."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

GENERATOR = Path(__file__).resolve().parents[1] / "scripts/generate-local-tls.py"


def test(profile, protected):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        ca, output, password = base / "ca", base / "ssl", base / "password"
        env = dict(os.environ, CA_DIR=str(ca), SSL_DIR=str(output))
        env.pop("TLS_CA_PASSWORD_FILE", None)
        password.write_text(secrets.token_hex(32) + "\n")
        password.chmod(0o600)
        if protected:
            env["TLS_CA_PASSWORD_FILE"] = str(password)

        def issue(*args, success=True):
            result = subprocess.run([sys.executable, GENERATOR, profile, "--host", "localhost", *args],
                                    env=env, capture_output=True, text=True, timeout=30)
            if (result.returncode == 0) != success:
                raise RuntimeError(f"{profile} unexpected generator result {result.returncode} {result.stderr}")

        issue()
        key = (ca / "ca.key").read_bytes()
        assert (b"ENCRYPTED" in key) == protected
        issue(success=False)
        issue("--renew")
        assert key == (ca / "ca.key").read_bytes()
        before = {p: p.read_bytes() for p in output.iterdir()}
        password.write_text(secrets.token_hex(32) + "\n")
        env["TLS_CA_PASSWORD_FILE"] = str(password)
        issue("--renew", success=False)
        assert before == {p: p.read_bytes() for p in output.iterdir()}


if __name__ == "__main__":
    os.umask(0o077)
    for name in ("mysql", "postgresql", "mongodb", "mariadb", "redis", "weaviate"):
        test(name, protected=True)
        test(name, protected=False)
        print(name, "PASS")
