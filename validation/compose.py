"""Isolated smoke tests. Run with python3 validation/compose.py mysql, etc."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
SETUPS = {
    "mysql": "MySQL/Version_8.4.6/Linux/mysql-compose",
    "mariadb": "MariaDB/Version_11/Linux/mariadb-compose",
    "mongodb": "MongoDB/Version_8/Linux/mongodb-compose",
    "postgres": "PostgreSQL/Version_18.6/Linux/postgres-compose",
    "weaviate": "Weaviate/Version_1.34",
    "proxy": "Weaviate/Version_1.34/reverse-proxy-traefik",
}


def main(kind):
    project = "dbtest-" + kind + "-" + uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(prefix=project) as tmp:
        base = Path(tmp)
        source = ROOT / "configs" / SETUPS[kind]
        work = base / "template" / source.name
        # Copy template assets only, never local credentials, volumes or backups.
        work.mkdir(parents=True)
        for file in source.rglob("*"):
            if not file.is_file() or file.is_symlink():
                continue
            relative = file.relative_to(source)
            if len(relative.parts) > 1 and relative.parts[0] not in ("scripts", "initdb", "dynamic"):
                continue
            if file.suffix not in (".yml", ".php", ".sh", ".js", ".sql") and file.name != ".env.example":
                continue
            (work / relative).parent.mkdir(exist_ok=True)
            shutil.copy(file, work / relative)
        for path in source.parent.glob("*"):
            if path.suffix in (".cnf", ".conf"):
                dest = work.parent / path.name
                shutil.copy(path, dest)
                if dest.suffix == ".cnf":
                    dest.chmod(0o777)  # Simulate permissive Windows bind mounts.
        env = {k: os.environ[k] for k in ("PATH", "HOME", "DOCKER_CONFIG", "DOCKER_HOST",
                                         "DOCKER_CONTEXT", "POSTGRES_VERSION", "MYSQL_VERSION")
               if k in os.environ}
        env.update(COMPOSE_PROJECT_NAME=project, CA_DIR=str(base / "ca"))
        files = ["-f", "docker-compose.yml"]
        if kind == "postgres":
            files += ["-f", "docker-compose.tls.yml"]

        def run(*cmd, success=True, stdin=None):
            result = subprocess.run(cmd, cwd=work, env=env, text=True, input=stdin,
                                    capture_output=True, timeout=240)
            if (result.returncode == 0) != success:
                raise RuntimeError(f"{cmd[0]} returned {result.returncode}: {result.stderr[-1100:]}")
            return result.stdout.strip()

        def compose(*cmd, **kwargs):
            return run("docker", "compose", *files, *cmd, **kwargs)

        def execute(*cmd, **kwargs):
            return compose("exec", "-T", kind, *cmd, **kwargs)

        run("python3", ROOT / "scripts/init-env.py")
        if kind == "mongodb":
            # Use a non-default administrator to exercise migrated installations.
            env["MONGO_ROOT_USER"] = "previous_admin"
            settings = json.loads(compose("config", "--format", "json"))
            assert settings["services"]["mongodb"]["environment"]["MONGO_INITDB_ROOT_USERNAME"] == "previous_admin"
            env["MONGO_ROOT_USER"] = ""
            compose("config", "--quiet", success=False)
            env["MONGO_ROOT_USER"] = "previous_admin"
        if kind == "proxy":
            env["WEAVIATE_DOMAIN"] = "localhost"
            shutil.copytree(source / "example-clients-python", work / "example-clients-python",
                            ignore=shutil.ignore_patterns("__pycache__", ".env", ".venv"))
        if kind != "weaviate":
            (work / "scripts").mkdir(exist_ok=True)
            shutil.copy(ROOT / "scripts/generate-local-tls.py", work / "scripts")
            run("sh", "./scripts/generate-local-tls.sh")
        config = work / "docker-compose.yml"
        text = config.read_text()
        assert "container_name:" not in text
        config.write_text(re.sub(r'127\.0\.0\.1:.*?:([0-9]+|\$\{WEAVIATE_PORT\})"', r'127.0.0.1:0:\1"', text))
        # Never pass real environment variables into a smoke test.
        try:
            compose("up", "-d", "--wait", "--wait-timeout", "100")
            if kind in ("mysql", "mariadb"):
                flags = ["--ssl", "--ssl-verify-server-cert"] if kind == "mariadb" else ["--ssl-mode=VERIFY_IDENTITY"]
                cmd = [kind, "--defaults-extra-file=/run/db-health/client.cnf", "-uroot",
                       "--host=localhost", "--protocol=TCP", "--ssl-ca=/etc/mysql/ssl/ca-cert.pem", *flags, "-N"]
                result = execute(*cmd, "-e", "SELECT @@max_connections,@@require_secure_transport,@@slow_query_log,@@secure_file_priv; SHOW STATUS LIKE 'Ssl_version';")
                print(result, flush=True)
                assert result.startswith("200\t1\t1\t" + ("/var/lib/mysql-files" if kind == "mariadb" else "NULL"))
                assert re.search(r"TLSv1\.[23]\b", result)
                assert execute("stat", "-c", "%a", "/etc/mysql/conf.d/my.cnf") == "644"
                disabled = "--skip-ssl" if kind == "mariadb" else "--ssl-mode=DISABLED"
                execute(*cmd[:3], "--protocol=TCP", "-h127.0.0.1", disabled, "-e", "SELECT 1", success=False)
                execute(*cmd, stdin=(work / "scripts/check_config.sql").read_text())
                # Exercise the native provisioning SQL on the matching server engine.
                sql = source.parents[1] / "Windows/init_scripts/init_users.sql"
                for _ in range(2):
                    execute(*cmd, stdin=sql.read_text())
                users = "User IN ('app_reader','app_admin') AND Host='127.0.0.1' AND ssl_type='ANY'"
                guard = ("authentication_string='invalid'" if kind == "mariadb"
                         else "authentication_string<>'' AND account_locked='Y'")
                assert execute(*cmd, "-e", f"SELECT COUNT(*) FROM mysql.user WHERE {users} AND {guard}") == "2"
                if kind == "mariadb":
                    assert execute(*cmd, "-e", "SELECT COUNT(*) FROM mysql.global_priv "
                                   "WHERE User IN ('app_admin','app_reader') AND Host='127.0.0.1' "
                                   "AND JSON_VALUE(Priv,'$.account_locked')=1") == "2"
            elif kind == "postgres":
                assert "rejects non-TLS" in run("./scripts/up-local-tls.sh")
                assert execute("stat", "-c", "%U:%G %a", "/etc/postgresql/ssl/server.key") == "postgres:postgres 600"
                execute("sh", "-ec", 'PGPASSWORD="$POSTGRES_PASSWORD" psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1', stdin=(work / "scripts/check_config.sql").read_text())
                run("./scripts/backup.sh")
                bundle = next((work / "backups").iterdir())
                sums = bundle / "SHA256SUMS"
                original = sums.read_bytes()
                binary = original.replace(b"  ", b" *").replace(b"\n", b"\r\n")
                for data in (original, binary):
                    sums.write_bytes(data)
                    run("./scripts/restore.sh", "--check", bundle)
                for data in (original + binary, b"0"*64 + binary[64:], binary.replace(b"*database", b"**database"), b""):
                    sums.write_bytes(data)
                    run("./scripts/restore.sh", "--check", bundle, success=False)
                sums.write_bytes(binary)
                env["CONFIRM_RESTORE"] = "appdb"
                run("./scripts/restore.sh", bundle)
            elif kind == "mongodb":
                cid = compose("ps", "-q", kind)
                run("docker", "cp", work / "ssl/client.pem", cid + ":/tmp/test-client.pem")
                args = ["mongosh", "--quiet", "--host", "localhost", "--tls",
                        "--tlsCAFile", "/etc/ssl/mongodb/test-ca.pem", "--tlsCertificateKeyFile",
                        "/tmp/test-client.pem", "--eval"]
                execute(*args[:7], "--eval", "db.adminCommand({ping:1})", success=False)
                execute(*args, """const app=db.getSiblingDB(process.env.MONGO_INITDB_DATABASE);
                    app.auth(process.env.MONGO_APP_USER,process.env.MONGO_APP_PASSWORD);
                    app.probe.insertOne({value:42});
                    if (app.probe.findOne().value !== 42) quit(1);
                    const roles=app.runCommand({connectionStatus:1}).authInfo.authenticatedUserRoles;
                    if (roles.length!==1 || roles[0].role!=="readWrite") quit(2);""")
                execute(*args, """const admin=db.getSiblingDB("admin");
                    admin.auth(process.env.MONGO_INITDB_ROOT_USERNAME,process.env.MONGO_INITDB_ROOT_PASSWORD);
                    const m=admin.runCommand({getParameter:1,authenticationMechanisms:1}).authenticationMechanisms;
                    if (String(m)!=="SCRAM-SHA-256") quit(1);""")
            else:
                proxy = kind == "proxy"
                service = "traefik" if proxy else kind
                port = compose("port", service, "443" if proxy else "8080").split(":")[-1]
                client = ["curl", "-fsS", "--noproxy", "*"]
                url = "http://127.0.0.1:" + port
                if proxy:
                    assert not compose("ps", "-q", "ollama")
                    services = json.loads(compose("--profile", "ollama", "config", "--format", "json"))["services"]
                    model = services["ollama"]
                    assert model["read_only"] and not model.get("ports")
                    assert "ALL" in model["cap_drop"] and "no-new-privileges:true" in model["security_opt"]
                    assert set(model["networks"]) == {"models"}
                    assert "models" in services["weaviate-db-proxy"]["networks"]
                    assert "models" not in services["traefik"]["networks"]
                    assert not json.loads(compose("config", "--format", "json"))["services"]["weaviate-db-proxy"].get("ports")
                    host = env["WEAVIATE_DOMAIN"]
                    url = f"https://{host}:{port}"
                    client += ["--resolve", f"{host}:{port}:127.0.0.1", "--cacert", "certs/ca.crt"]
                key = next(x for x in (work / ".env").read_text().splitlines() if x.startswith("WEAVIATE_API_KEYS=")).split("=")[1].split(",")[0]
                meta = run(*client, "-H", "@-", url + "/v1/meta", stdin=f"Authorization: Bearer {key}\n")
                assert not json.loads(meta)["modules"]
                if proxy:
                    env.update(WEAVIATE_API_KEY=key, WEAVIATE_URL=url)
                    assert "Transport Layer Security" in run(sys.executable, "example-clients-python/weaviate-rest-minimal.py")
                    run("curl", "--noproxy", "*", "-fsS", "--cacert", "certs/ca.crt",
                        f"https://127.0.0.1:{port}/v1/meta", success=False)
                else:
                    user = (work / ".env").read_text().split("WEAVIATE_API_KEYS=")[1].splitlines()[0].split(",")[1]
                    assert run(*client, "-o", os.devnull, "-w", "%{http_code}", "-H", "@-",
                               "-H", "Content-Type: application/json", "-d", '{"class":"Blocked"}',
                               url + "/v1/schema", stdin=f"Authorization: Bearer {user}\n", success=False) == "403"
                assert run(*client, "-o", os.devnull, "-w", "%{http_code}", url + "/v1/schema", success=False) == "401"
            print(kind, "PASS", flush=True)
        finally:
            compose("down", "--volumes", "--remove-orphans")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", choices=SETUPS)
    main(parser.parse_args().setup)
