"""Generate a private .env from one of the repository's Compose templates."""
import os
import secrets
from pathlib import Path


def generate(template):
    entries = dict(line.split("=", 1) for line in template.splitlines()
                   if line and not line.startswith("#") and "=" in line)
    output = []
    count = 0
    for line in template.splitlines():
        key, sep, value = line.partition("=")
        if sep and (key.endswith("_PASSWORD") or key == "WEAVIATE_API_KEYS"):
            if value.strip():
                raise SystemExit(f"Expected an empty template field for {key}")
            users = entries.get("WEAVIATE_API_USERS", "").split(",") if key == "WEAVIATE_API_KEYS" else [key]
            if any(not user.strip() for user in users):
                raise SystemExit("Set WEAVIATE_API_USERS to a nonempty comma-separated list")
            line = key + "=" + ",".join(secrets.token_hex(32) for _ in users)
            count += len(users)
        output.append(line)
    if not count:
        raise SystemExit("No password or API key fields found")
    return "\n".join(output) + "\n"


if __name__ == "__main__":
    try:
        content = generate(Path(".env.example").read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"Cannot read .env.example in {Path.cwd()}: {exc}") from None
    if os.name == "nt":
        print("Restrict Windows ACLs on the directory and .env to the operating account.")
    try:
        with open(".env", "x", encoding="utf-8",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            stream.write(content)
    except FileExistsError:
        raise SystemExit("Keeping existing .env. Review and rotate credentials manually.")
    print("Created .env. Review users, permissions and settings before starting.")
