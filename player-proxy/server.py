#!/usr/bin/env python3
"""Publish TorrServer and add an H.264 HLS fallback for browsers without HEVC."""

import os
import re
import select
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UPSTREAM = os.environ.get("UPSTREAM", "http://torrserver:8090").rstrip("/")
BIND = os.environ.get("BIND", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8090"))
ROOT = Path(os.environ.get("FALLBACK_ROOT", "/tmp/fallback"))
HERE = Path(__file__).resolve().parent
JS = (HERE / "fallback.js").read_bytes()
FALLBACK_RE = re.compile(r"^/fallback/([0-9a-fA-F]{40})/(\d+)/(\d+)/(master\.m3u8|seg\d+\.ts)$")
jobs = {}
jobs_lock = threading.Lock()


def start_job(key, hash_id, index, audio):
    with jobs_lock:
        job = jobs.get(key)
        if job and job["proc"].poll() is None:
            return job
        directory = ROOT / key
        directory.mkdir(parents=True, exist_ok=True)
        playlist = directory / "master.m3u8"
        source = (
            f"{UPSTREAM}/stream/?link={hash_id}&index={index}&play"
        )
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-i", source,
            "-map", "0:v:0", "-map", "0:a:0?",
            "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
            "-profile:v", "baseline", "-pix_fmt", "yuv420p",
            "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
            "-c:a", "aac", "-ac", "2", "-b:a", "128k",
            "-f", "hls", "-hls_time", "4", "-hls_list_size", "0",
            "-hls_playlist_type", "event",
            "-hls_segment_filename", str(directory / "seg%05d.ts"),
            str(playlist),
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        job = {"proc": proc, "dir": directory, "playlist": playlist}
        jobs[key] = job
        return job


def wait_playlist(job, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if job["playlist"].exists() and b"#EXTINF" in job["playlist"].read_bytes():
            return True
        if job["proc"].poll() is not None:
            err = job["proc"].stderr.read() if job["proc"].stderr else b""
            raise RuntimeError(err.decode("utf-8", "replace")[:500] or "ffmpeg exited")
        time.sleep(0.3)
    raise TimeoutError("fallback playlist was not ready")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("[player-proxy]", fmt % args)

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def do_HEAD(self):
        self._handle()

    def do_OPTIONS(self):
        self._handle()

    def _handle(self):
        path = self.path.split("?", 1)[0]
        if path == "/fallback.js":
            self._bytes(200, "application/javascript", JS)
            return
        match = FALLBACK_RE.match(path)
        if match:
            self._fallback(match)
            return
        self._proxy()

    def _bytes(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _fallback(self, match):
        hash_id, index, audio, name = match.groups()
        key = f"{hash_id}-{index}-{audio}"
        try:
            job = start_job(key, hash_id, index, audio)
            if name == "master.m3u8":
                wait_playlist(job, 60)
            target = job["dir"] / name
            if not target.exists():
                self._bytes(404, "text/plain", b"segment is not ready\n")
                return
            kind = "application/vnd.apple.mpegurl" if name.endswith(".m3u8") else "video/mp2t"
            self._bytes(200, kind, target.read_bytes())
        except Exception as exc:
            self._bytes(502, "text/plain", str(exc).encode()[:500])

    def _proxy(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in {"host", "accept-encoding", "connection"}}
        headers["Connection"] = "close"
        req = Request(UPSTREAM + self.path, data=body, headers=headers, method=self.command)
        try:
            upstream = urlopen(req, timeout=None)
        except HTTPError as exc:
            upstream = exc
        except URLError as exc:
            self._bytes(502, "text/plain", str(exc.reason).encode()[:300])
            return
        status = getattr(upstream, "status", getattr(upstream, "code", 200))
        content_type = upstream.headers.get("Content-Type", "application/octet-stream")
        if "text/html" in content_type:
            payload = upstream.read()
            if b"</head>" in payload:
                payload = payload.replace(
                    b"</head>",
                    b'<script src="/fallback.js"></script></head>',
                    1,
                )
            self.send_response(status)
            for key, value in upstream.headers.items():
                if key.lower() in {"content-length", "transfer-encoding", "content-encoding", "connection"}:
                    continue
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
            return
        self.close_connection = True
        self.send_response(status)
        for key, value in upstream.headers.items():
            if key.lower() in {"transfer-encoding", "content-encoding", "connection", "content-length"}:
                continue
            self.send_header(key, value)
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command == "HEAD":
            upstream.close()
            return
        while True:
            chunk = upstream.read(64 * 1024)
            if not chunk:
                break
            self.wfile.write(f"{len(chunk):X}\r\n".encode())
            self.wfile.write(chunk)
            self.wfile.write(b"\r\n")
        self.wfile.write(b"0\r\n\r\n")


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
