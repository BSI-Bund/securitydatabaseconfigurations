"""Issue development certificates for the database templates with OpenSSL 3."""
import argparse
import ipaddress
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile


PROFILES = {
    "mariadb": ("ca-cert.pem", "server-cert.pem", "server-key.pem"),
    "mysql": ("ca-cert.pem", "server-cert.pem", "server-key.pem"),
    "postgresql": ("ca.crt", "server.crt", "server.key"),
    "mongodb": ("test-ca.pem", "test-server1.pem", "client.pem"),
    "weaviate": ("ca.crt", "local.crt", "local.key"),
    "redis": ("ca.crt", "server.crt", "server.key"),
}


def openssl(*args):
    result = subprocess.run([os.environ.get("OPENSSL", "openssl"), *args],
                            stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip()
                         or f"openssl {args[0]} failed")
    return result.stdout


def identity(host):
    if "%" in host:
        raise ValueError("Scoped IP addresses are not supported")
    try:
        return "IP", str(ipaddress.ip_address(host))
    except ValueError:
        label = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
        if len(host) > 253 or not all(re.fullmatch(label, part) for part in host.split(".")):
            raise ValueError(f"Invalid DNS name or IP address: {host!r}") from None
        return "DNS", host


def prepare_ca(directory, profile, days, password_file):
    key, cert = directory / "ca.key", directory / "ca.crt"
    if key.is_symlink() or cert.is_symlink():
        raise ValueError("CA files must not be symbolic links")
    passin = ["-passin", "file:" + str(password_file)] if password_file else []
    if not key.exists() and not cert.exists():
        protection = ["-passout", "file:" + str(password_file)] if password_file else ["-noenc"]
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            work = Path(tmp)
            openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:secp384r1", "-sha384", *protection,
                    "-days", "1825", "-subj", f"/CN=Local {profile} Dev CA",
                    "-keyout", work / "ca.key", "-out", work / "ca.crt",
                    "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                    "-addext", "keyUsage=critical,keyCertSign,cRLSign")
            (work / "ca.key").rename(key)
            (work / "ca.crt").rename(cert)
    if not (key.is_file() and cert.is_file()):
        raise ValueError("CA_DIR must contain both ca.key and ca.crt, or neither")
    if os.name != "nt" and key.stat().st_mode & 0o077:
        raise ValueError("Restrict ca.key to its owner (chmod 600)")
    encrypted = b"ENCRYPTED" in key.read_bytes().split(b"\n", 2)[0]
    if encrypted and not password_file:
        raise ValueError("This CA requires TLS_CA_PASSWORD_FILE")
    if password_file and not encrypted:
        raise ValueError("Existing CA is unencrypted. Use a new CA_DIR for a protected CA.")
    if openssl("pkey", "-in", key, *passin, "-pubout") != openssl("x509", "-in", cert, "-pubkey", "-noout"):
        raise ValueError("CA certificate and key do not match")
    try:
        openssl("x509", "-in", cert, "-noout", "-checkend", str(days * 86400))
    except ValueError:
        raise ValueError("CA expires too soon. Shorten DAYS or provision a new CA.") from None
    return key, cert, passin


def issue(work, ca, days, names, key_options):
    role = "server" if names else "client"
    key, csr, crt = (work / f"{role}.{ext}" for ext in ("key", "csr", "crt"))
    cn = names[0][1] if names and len(names[0][1]) <= 64 else f"local-{role}"
    openssl("req", "-newkey", *key_options, "-noenc", "-subj", f"/CN={cn}",
            "-keyout", key, "-out", csr)
    extensions = work / f"{role}.cnf"
    usage = "digitalSignature"
    content = ("basicConstraints=critical,CA:FALSE\n"
               f"keyUsage=critical,{usage}\nextendedKeyUsage={role}Auth\n")
    if names:
        content += "subjectAltName=" + ",".join(f"{kind}:{name}" for kind, name in names) + "\n"
    extensions.write_text(content, encoding="ascii")
    openssl("x509", "-req", "-in", csr, "-CA", ca[1], "-CAkey", ca[0], *ca[2],
            "-set_serial", "0x" + secrets.token_hex(16), "-days", str(days),
            "-sha384", "-extfile", extensions, "-out", crt)
    check = ["verify", "-CAfile", ca[1], "-purpose", "ssl" + role]
    if not names:
        openssl(*check, crt)
    for kind, name in names:
        openssl(*check, "-verify_ip" if kind == "IP" else "-verify_hostname", name, crt)
    return key.read_bytes(), crt.read_bytes()


def generate(args):
    profile = args.profile
    filenames = PROFILES[profile]
    key_options = ("ec", "-pkeyopt", "ec_paramgen_curve:secp384r1")
    if args.windows and profile == "mongodb":
        # mongod on Windows imports PEM private keys only with the rsaEncryption OID.
        # The CA private key never goes to mongod. Keep the existing trust chain.
        key_options = ("rsa:4096",)
        filenames = ("test-ca.pem", "mongo-server1.pem", "mongo-client.pem")
    if profile == "redis" and not args.host:
        raise ValueError("Specify the Redis database endpoint with --host")
    if not 1 <= args.days <= 1824:
        raise ValueError("DAYS must be between 1 and 1824")
    hosts = list(args.host)
    if profile == "weaviate":
        if not hosts:
            hosts.append(os.environ.get("WEAVIATE_DOMAIN", "weaviate.docker.localhost"))
    elif profile != "redis":
        hosts = ["postgres" if profile == "postgresql" else profile, "localhost", "127.0.0.1", "::1"] + hosts
    names = [identity(host) for host in dict.fromkeys(hosts)]
    output = Path(os.environ.get("SSL_DIR", "certs" if profile == "weaviate" else "ssl"))
    data = Path(os.environ.get("XDG_DATA_HOME") or os.environ.get("LOCALAPPDATA")
                or Path.home() / ".local/share")
    ca_dir = Path(os.environ.get("CA_DIR") or data / "db-sec-conf" / f"{profile}-dev-ca")
    if not os.environ.get("SSL_DIR", "ssl").strip() or output.is_symlink() or ca_dir.is_symlink():
        raise ValueError("Use real, nonempty certificate directories")
    output, ca_dir = output.resolve(), ca_dir.resolve()
    if ca_dir == output or output in ca_dir.parents or ca_dir in output.parents:
        raise ValueError("CA_DIR must be outside SSL_DIR and both directories must be separate")
    if any((p / ".git").exists() for p in (ca_dir, *ca_dir.parents)):
        raise ValueError("Keep CA_DIR outside the Git checkout")
    password_file = None
    if "TLS_CA_PASSWORD_FILE" in os.environ:
        password_file = Path(os.environ["TLS_CA_PASSWORD_FILE"])
        if password_file.is_symlink() or not password_file.is_file():
            raise ValueError("Provide a regular CA password file")
        password_file = password_file.resolve()
        if output in password_file.parents or ca_dir in password_file.parents or any(
                (p / ".git").exists() for p in password_file.parents):
            raise ValueError("Keep the password file outside Git, SSL_DIR and CA_DIR")
        if os.name != "nt" and password_file.stat().st_mode & 0o077:
            raise ValueError("Restrict the password file to its owner (chmod 600)")
        with password_file.open("rb") as password:
            if not password.readline(1024).strip():
                raise ValueError("The CA password must not be empty")
    targets = [output / name for name in filenames]
    for path in targets:
        if path.is_symlink() or (path.exists() and (not args.renew or not path.is_file())):
            raise ValueError(f"Refusing to overwrite {path}. Use --renew only for local certificates.")
    if args.renew:
        public = ca_dir / "ca.crt"
        if not targets[0].is_file() or not public.is_file() or targets[0].read_bytes() != public.read_bytes():
            raise ValueError("Renewal requires the original CA and matching deployed CA certificate")
    if not openssl("version").startswith(b"OpenSSL 3."):
        raise ValueError("OpenSSL 3 required. Set OPENSSL to the executable path.")
    ca_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != "nt" and ca_dir.stat().st_mode & 0o077:
        raise ValueError("Use a private CA_DIR with mode 0700")
    lock = ca_dir / ".issuing"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"CA is locked. Check for an active generator before removing {lock}") from None
    try:
        ca = prepare_ca(ca_dir, profile, args.days, password_file)
        with tempfile.TemporaryDirectory(dir=ca_dir) as tmp:
            server_key, server_cert = issue(Path(tmp), ca, args.days, names, key_options)
            files = [(ca[1].read_bytes(), 0o644)]
            if profile == "mongodb":
                client_key, client_cert = issue(Path(tmp), ca, args.days, [], key_options)
                files += [(server_key + server_cert, 0o600), (client_key + client_cert, 0o600)]
            else:
                files += [(server_cert, 0o644), (server_key, 0o600)]
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            for path, (content, mode) in zip(targets, files):
                staged = Path(tmp) / path.name
                staged.write_bytes(content)
                if os.name != "nt":
                    staged.chmod(mode)
            for path in targets:
                staged = Path(tmp) / path.name
                if args.renew:
                    staged.replace(path)
                else:
                    os.link(staged, path)
    finally:
        lock.rmdir()
    print(f"Verified {profile} certificates for {', '.join(dict.fromkeys(hosts))}")
    print(f"Files in {output}: {', '.join(filenames)}")
    print(f"Private development CA stays in {ca_dir}")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--windows", action="store_true", help="use Windows template filenames")
    parser.add_argument("--host", action="append", default=[], help="DNS name or IP, repeatable")
    parser.add_argument("--days", type=int, default=os.environ.get("DAYS", "365"))
    parser.add_argument("--renew", action="store_true", help="replace local files using the same CA")
    try:
        generate(parser.parse_args())
    except (OSError, ValueError) as error:
        sys.exit(f"TLS generation failed: {error}")
