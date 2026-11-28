#!/usr/bin/env python3
"""Add the public indexers and point TorrServer search at Prowlarr."""

import json
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

PROWLARR = "http://prowlarr:9696"
TORRSERVER = "http://torrserver:8090"
FLARE_HOST = "http://flaresolverr:8191/"
CONFIG_XML = Path("/prowlarr/config.xml")

# definitionName from Prowlarr's Cardigann list.
INDEXERS = [
    "1337x",
    "eztv",
    "kickasstorrents-ws",
    "limetorrents",
    "nyaasi",
    "rutor",
    "thepiratebay",
    "torrentdownloads",
    "torrentproject2",
    "yts",
]
# These sites sit behind Cloudflare.
FLARE = {"1337x", "eztv", "kickasstorrents-ws", "torrentdownloads"}


def request(url, method="GET", body=None, headers=None, timeout=120):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise RuntimeError(f"{method} {url} -> {exc.code} {detail}") from exc
    if not raw:
        return None
    return json.loads(raw)


def api_key():
    deadline = time.time() + 180
    while time.time() < deadline:
        if CONFIG_XML.exists():
            key = ET.parse(CONFIG_XML).getroot().findtext("ApiKey")
            if key:
                return key
        time.sleep(2)
    raise RuntimeError("Prowlarr did not write an API key")


def prowlarr(key, path, method="GET", body=None, timeout=120):
    return request(
        PROWLARR + path,
        method=method,
        body=body,
        headers={"X-Api-Key": key},
        timeout=timeout,
    )


def open_auth(key):
    host = prowlarr(key, "/api/v1/config/host")
    if not isinstance(host, dict):
        return
    if host.get("authenticationMethod") == "none":
        return
    host["authenticationMethod"] = "none"
    host["authenticationRequired"] = "disabled"
    prowlarr(key, "/api/v1/config/host", "PUT", host)


def flare_tag(key):
    proxies = prowlarr(key, "/api/v1/indexerProxy") or []
    proxy = next((item for item in proxies if item.get("implementation") == "FlareSolverr"), None)
    if proxy is None:
        schemas = prowlarr(key, "/api/v1/indexerProxy/schema")
        schema = next(item for item in schemas if item.get("implementation") == "FlareSolverr")
        for field in schema.get("fields") or []:
            if field.get("name") == "host":
                field["value"] = FLARE_HOST
        schema["name"] = "FlareSolverr"
        proxy = prowlarr(key, "/api/v1/indexerProxy", "POST", schema)
    tags = prowlarr(key, "/api/v1/tag") or []
    tag = next((item for item in tags if item.get("label") == "flaresolverr"), None)
    if tag is None:
        tag = prowlarr(key, "/api/v1/tag", "POST", {"label": "flaresolverr"})
    tag_id = tag["id"]
    if tag_id not in (proxy.get("tags") or []):
        proxy["tags"] = [tag_id]
        prowlarr(key, f"/api/v1/indexerProxy/{proxy['id']}", "PUT", proxy)
    return tag_id


def add_indexers(key, tag_id):
    existing = {
        row.get("definitionName")
        for row in (prowlarr(key, "/api/v1/indexer") or [])
    }
    schemas = prowlarr(key, "/api/v1/indexer/schema")
    by_name = {row.get("definitionName"): row for row in schemas}
    failed = []
    for name in INDEXERS:
        if name in existing:
            continue
        schema = by_name.get(name)
        if schema is None:
            failed.append(name)
            continue
        schema["enable"] = True
        schema["appProfileId"] = schema.get("appProfileId") or 1
        if name in FLARE:
            schema["tags"] = [tag_id]
        try:
            prowlarr(key, "/api/v1/indexer?forceSave=true", "POST", schema, timeout=300)
            print(f"added {schema.get('name') or name}", flush=True)
        except (RuntimeError, TimeoutError, urllib.error.URLError) as exc:
            failed.append(name)
            print(f"failed {name}: {exc}", flush=True)
    return failed


def sync_torrserver(key):
    rows = prowlarr(key, "/api/v1/indexer") or []
    urls = []
    for row in rows:
        if row.get("enable") is False or row.get("id") is None:
            continue
        if str(row.get("protocol") or "torrent").lower() not in {"torrent", "unknown"}:
            continue
        urls.append(
            {
                "Host": f"{PROWLARR}/{row['id']}",
                "Key": key,
                "Name": row.get("name") or str(row["id"]),
                "Categories": "",
                "CatType": "all",
            }
        )
    current = request(TORRSERVER + "/settings", "POST", {"action": "get"})
    same = (
        isinstance(current, dict)
        and current.get("EnableTorznabSearch") is True
        and current.get("TorznabUrls") == urls
    )
    if same:
        print(f"TorrServer already searches {len(urls)} indexers")
        return
    current["EnableTorznabSearch"] = True
    current["TorznabUrls"] = urls
    request(TORRSERVER + "/settings", "POST", {"action": "set", "sets": current})
    print(f"TorrServer search set to {len(urls)} indexers")


def main():
    key = api_key()
    open_auth(key)
    tag_id = flare_tag(key)
    failed = add_indexers(key, tag_id)
    sync_torrserver(key)
    if failed:
        raise SystemExit("not added: " + ", ".join(failed))


if __name__ == "__main__":
    main()
