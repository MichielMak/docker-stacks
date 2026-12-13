"""Prometheus exporter for the state of Komodo resources.

Komodo has no metrics endpoint (moghtech/komodo#1600), and Core doesn't log
failed procedures or syncs. On every scrape this reads the Komodo API and
exposes each resource's current state:

    komodo_up                                   1 when the API answered
    komodo_scrape_duration_seconds
    komodo_<kind>_state{name="...", state="..."} 1 for the current state
    komodo_procedure_schedule_error{name="..."} 1 when the schedule doesn't parse
    komodo_server_info{name="...", version="..."}

<kind> is procedure, action, sync, repo, stack or server. States are lower
case, as Komodo names them (ok, failed, running, unhealthy, notok, ...).

Standard library only. Needs KOMODO_URL, KOMODO_API_KEY and KOMODO_API_SECRET
(a key of a user with Read on these resources). Never logs the key or the
API responses.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

URL = os.environ.get("KOMODO_URL", "http://komodo-core:30160").rstrip("/")
KEY = os.environ.get("KOMODO_API_KEY", "")
SECRET = os.environ.get("KOMODO_API_SECRET", "")
PORT = int(os.environ.get("PORT", "9821"))
TIMEOUT = float(os.environ.get("KOMODO_TIMEOUT_SECONDS", "10"))

# metric kind -> Komodo list request
KINDS = {
    "procedure": "ListProcedures",
    "action": "ListActions",
    "sync": "ListResourceSyncs",
    "repo": "ListRepos",
    "stack": "ListStacks",
    "server": "ListServers",
}


def read(request_type):
    body = json.dumps({"type": request_type, "params": {"limit": 0}}).encode()
    req = urllib.request.Request(
        f"{URL}/read",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Api-Key": KEY,
            "X-Api-Secret": SECRET,
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.load(resp)


def label(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def collect():
    start = time.monotonic()
    lines = []
    up = 1
    for kind, request_type in KINDS.items():
        try:
            items = read(request_type)
        except (urllib.error.URLError, OSError, ValueError) as e:
            # The error names the request and the HTTP status, not the response body.
            print(f"{request_type} failed: {type(e).__name__}: {getattr(e, 'code', '')} {getattr(e, 'reason', '')}",
                  file=sys.stderr, flush=True)
            up = 0
            continue
        metric = f"komodo_{kind}_state"
        lines.append(f"# TYPE {metric} gauge")
        for item in items:
            name = label(item.get("name", ""))
            info = item.get("info") or {}
            state = label(str(info.get("state", "unknown")).lower())
            lines.append(f'{metric}{{name="{name}",state="{state}"}} 1')
            if kind == "procedure":
                error = 1 if info.get("schedule_error") else 0
                lines.append(f'komodo_procedure_schedule_error{{name="{name}"}} {error}')
            if kind == "server":
                version = label(info.get("version", ""))
                lines.append(f'komodo_server_info{{name="{name}",version="{version}"}} 1')
    lines.append("# TYPE komodo_up gauge")
    lines.append(f"komodo_up {up}")
    lines.append("# TYPE komodo_scrape_duration_seconds gauge")
    lines.append(f"komodo_scrape_duration_seconds {time.monotonic() - start:.3f}")
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/metrics":
            body, status = collect().encode(), 200
        elif self.path == "/health":
            body, status = b"ok\n", 200
        else:
            body, status = b"not found\n", 404
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # no access log: vmagent scrapes every 30s


if __name__ == "__main__":
    if not KEY or not SECRET:
        print("KOMODO_API_KEY or KOMODO_API_SECRET is not set: komodo_up stays 0", file=sys.stderr, flush=True)
    print(f"komodo-exporter on :{PORT}, reading {URL}", flush=True)
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
