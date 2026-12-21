"""Authenticated HTTPS requests through the local Traefik router."""
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import ssl
from urllib.parse import urlsplit

CA = Path(__file__).resolve().parents[1] / "certs" / "ca.crt"


def api(method, path, body=None, timeout=30):
    key = os.environ.get("WEAVIATE_API_KEY")
    if not key:
        raise SystemExit("Set WEAVIATE_API_KEY to one configured client key")
    url = urlsplit(os.getenv("WEAVIATE_URL", "https://weaviate.docker.localhost"))
    if url.scheme != "https" or not url.hostname or url.path not in ("", "/"):
        raise SystemExit("Use an HTTPS origin for WEAVIATE_URL")
    client = HTTPSConnection(url.hostname, url.port, timeout=timeout,
                             context=ssl.create_default_context(cafile=str(CA)))
    try:
        client.request(method, "/v1/" + path, json.dumps(body) if body is not None else None,
                       {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        response = client.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"{method} {path}: HTTP {response.status}")
        content = response.read()
        return json.loads(content) if content else None
    finally:
        client.close()


def ensure_collection(schema):
    collections = api("GET", "schema").get("classes", [])
    if not any(item["class"] == schema["class"] for item in collections):
        api("POST", "schema", schema)
