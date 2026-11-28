#!/usr/bin/env python3
"""Start one optional app. Seerr also starts the request path."""

import json
import re
import subprocess
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SETS = {
    "seerr": ["seerr", "stream-bridge", "prowlarr", "flaresolverr"],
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
    ready = {name: all(service in running for service in services) for name, services in SETS.items()}
    if ready.get("seerr") and not Path("/stack/state/seerr-wired").exists():
        ready["seerr"] = False
    return ready


def stack_env():
    vals = {}
    for line in Path("/stack/.env").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        vals[key.strip()] = value.strip().strip('"').strip("'")
    return vals


def config_root():
    raw = stack_env().get("CONFIG_ROOT", "./config")
    path = Path(raw)
    if not path.is_absolute():
        path = Path("/stack") / path
    return path


def set_env(key, value):
    path = Path("/stack/.env")
    lines = path.read_text().splitlines()
    found = False
    out = []
    for line in lines:
        if line.startswith(key + "="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n")


def wait_text(path, pattern, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if path.exists():
            match = re.search(pattern, path.read_text(errors="replace"))
            if match:
                return match.group(1)
        time.sleep(2)
    return None


def wire_seerr():
    root = config_root()
    key = wait_text(root / "prowlarr" / "config.xml", r"<ApiKey>([^<]+)</ApiKey>", 180)
    if not key:
        return False, "Prowlarr did not write an API key"
    set_env("PROWLARR_API_KEY", key)
    recreated = compose("up", "-d", "--no-deps", "--force-recreate", "stream-bridge")
    if recreated.returncode != 0:
        return False, "stream bridge did not reload the Prowlarr key"

    settings_path = root / "seerr" / "settings.json"
    deadline = time.time() + 180
    while time.time() < deadline and not settings_path.exists():
        time.sleep(2)
    if not settings_path.exists():
        return False, "Seerr did not write settings"
    compose("stop", "seerr")
    data = json.loads(settings_path.read_text())
    hook = data.setdefault("notifications", {}).setdefault("agents", {}).setdefault("webhook", {})
    hook["enabled"] = True
    hook["types"] = 4 + 128
    hook.setdefault("options", {})["webhookUrl"] = "http://stream-bridge:8765/hook"
    settings_path.write_text(json.dumps(data, indent=2))
    started = compose("up", "-d", "--no-deps", "seerr")
    if started.returncode != 0:
        return False, "Seerr did not restart with the webhook"
    Path("/stack/state").mkdir(parents=True, exist_ok=True)
    Path("/stack/state/seerr-wired").write_text("ok\n")
    return True, "Seerr approvals now go to TorrServer"


def install(name):
    result = compose("--profile", name, "up", "-d", "--no-deps", "--build", *SETS[name])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        return False, detail[-600:]
    if name == "seerr":
        return wire_seerr()
    return True, ""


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
