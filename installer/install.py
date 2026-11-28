#!/usr/bin/env python3
"""Start one optional app. Seerr also starts the stream bridge. Prowlarr also starts FlareSolverr."""

import json
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SETS = {
    "seerr": ["seerr", "stream-bridge"],
    "jellyfin": ["jellyfin"],
    "sonarr": ["sonarr"],
    "radarr": ["radarr"],
    "prowlarr": ["prowlarr", "flaresolverr"],
    "transmission": ["transmission"],
}

PROFILES = list(SETS)


def compose(*args):
    cmd = [
        "docker", "compose",
        "-f", "/stack/compose.yaml",
        "--env-file", "/stack/.env",
    ]
    for name in PROFILES:
        cmd.extend(["--profile", name])
    cmd.extend(args)
    return subprocess.run(cmd, cwd="/stack", capture_output=True, text=True)


def status():
    result = compose("ps", "--status", "running", "--format", "{{.Service}}")
    running = set(result.stdout.split())
    return {name: all(service in running for service in services) for name, services in SETS.items()}


def install(name):
    result = compose("--profile", name, "up", "-d", "--no-deps", "--build", *SETS[name])
    detail = (result.stderr or result.stdout or "").strip()
    return result.returncode == 0, detail[-600:]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("[installer]", fmt % args)

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        if self.path.split("?", 1)[0] != "/status":
            self._send(404, {"error": "not found"})
            return
        self._send(200, status())

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        prefix = "/install/"
        if not path.startswith(prefix):
            self._send(404, {"error": "not found"})
            return
        name = path[len(prefix):]
        if name not in SETS:
            self._send(400, {"error": "unknown app"})
            return
        ok, detail = install(name)
        self._send(200 if ok else 500, {"ok": ok, "detail": detail, **status()})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8780), Handler).serve_forever()
