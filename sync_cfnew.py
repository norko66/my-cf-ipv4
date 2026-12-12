#!/usr/bin/env python3
"""Validate best-cf-ip.txt and synchronize the complete list to CFNEW KV config."""

import ipaddress
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter


DOMAIN_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def parse_endpoint(line, line_number):
    raw = line.strip().lstrip("\ufeff")
    if not raw or raw.startswith("#"):
        return None

    endpoint, marker, remark = raw.partition("#")
    endpoint = endpoint.strip()
    if not endpoint:
        raise ValueError(f"line {line_number}: empty endpoint")

    if endpoint.startswith("["):
        match = re.fullmatch(r"\[([^\]]+)\]:(\d+)", endpoint)
        if not match:
            raise ValueError(f"line {line_number}: invalid bracketed IPv6 endpoint")
        host, port_text = match.groups()
        try:
            address = ipaddress.IPv6Address(host)
        except ValueError as exc:
            raise ValueError(f"line {line_number}: invalid IPv6 address") from exc
        kind = "IPv6"
        normalized_host = f"[{address.compressed}]"
    else:
        host, separator, port_text = endpoint.rpartition(":")
        if not separator or not host:
            raise ValueError(f"line {line_number}: expected host:port")

        if ":" in host:
            try:
                address = ipaddress.IPv6Address(host)
            except ValueError as exc:
                raise ValueError(
                    f"line {line_number}: invalid IPv6; use [IPv6]:port"
                ) from exc
            kind = "IPv6"
            normalized_host = f"[{address.compressed}]"
        else:
            try:
                address = ipaddress.IPv4Address(host)
                kind = "IPv4"
                normalized_host = str(address)
            except ValueError:
                domain = host.rstrip(".")
                labels = domain.split(".")
                if (
                    len(domain) > 253
                    or len(labels) < 2
                    or any(
                        len(label) > 63 or not DOMAIN_LABEL.fullmatch(label)
                        for label in labels
                    )
                ):
                    raise ValueError(f"line {line_number}: invalid domain/IP host")
                kind = "DOMAIN"
                normalized_host = domain

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError(f"line {line_number}: port is not numeric") from exc
    if not 1 <= port <= 65535:
        raise ValueError(f"line {line_number}: port must be 1-65535")

    normalized = f"{normalized_host}:{port}"
    if marker:
        normalized += f"#{remark.strip()}"
    return kind, normalized


def main():
    with open("best-cf-ip.txt", "r", encoding="utf-8-sig") as handle:
        source_lines = handle.readlines()

    output = []
    counts = Counter()
    for line_number, line in enumerate(source_lines, start=1):
        parsed = parse_endpoint(line, line_number)
        if parsed is None:
            continue
        kind, normalized = parsed
        counts[kind] += 1
        output.append(normalized)

    # Fail closed: require IPv4, IPv6 and exactly the NORKO-owned domain.
    missing = [kind for kind in ("IPv4", "DOMAIN", "IPv6") if counts[kind] == 0]
    if missing:
        raise RuntimeError(
            "refusing to sync: missing required node types: " + ", ".join(missing)
        )
    domain_hosts = [
        item.split("#", 1)[0].rsplit(":", 1)[0].lower()
        for item in output
        if "." in item.split("#", 1)[0].rsplit(":", 1)[0]
        and not item.split("#", 1)[0].rsplit(":", 1)[0].replace(".", "").isdigit()
    ]
    if domain_hosts != ["cf.norko66.eu.org"]:
        raise RuntimeError(
            "refusing to sync: expected only cf.norko66.eu.org, got: "
            + ", ".join(domain_hosts or ["no DOMAIN entries"])
        )

    yx = "\n".join(output)
    if len(yx) > 262144:
        raise RuntimeError(f"yx is too large ({len(yx)} characters; limit 262144)")

    worker_url = os.environ.get("CFNEW_WORKER_URL", "").strip().rstrip("/")
    entry_path = os.environ.get("CFNEW_ENTRY_PATH", "").strip()
    if not worker_url or not entry_path:
        raise RuntimeError(
            "missing GitHub Actions secrets: CFNEW_WORKER_URL and CFNEW_ENTRY_PATH"
        )

    parsed_url = urllib.parse.urlsplit(worker_url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise RuntimeError("CFNEW_WORKER_URL must be an HTTPS Worker root URL")
    if parsed_url.path not in ("", "/") or parsed_url.query or parsed_url.fragment:
        raise RuntimeError(
            "CFNEW_WORKER_URL must be the Worker root URL without a path/query"
        )
    if not entry_path.startswith("/"):
        entry_path = "/" + entry_path
    entry_path = entry_path.rstrip("/")
    if entry_path == "/" or "?" in entry_path or "#" in entry_path:
        raise RuntimeError("CFNEW_ENTRY_PATH must be the UUID or custom path, e.g. /admin")

    api_url = worker_url + entry_path + "/api/config"
    payload = {
        "yx": yx,
        "yxURL": "",
        "epd": "yes",
        "epi": "yes",
        "egi": "no",
        "ena": "no",
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        api_url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "NORKO-MY-CF-IPV4-CFNEW-Sync/1.0",
        },
        method="POST",
    )

    last_error = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                response_text = response.read().decode("utf-8", errors="replace")
                if response.status < 200 or response.status >= 300:
                    raise RuntimeError(f"CFNEW API returned HTTP {response.status}")
            try:
                response_json = json.loads(response_text) if response_text else {}
            except json.JSONDecodeError:
                response_json = {}
            if isinstance(response_json, dict):
                if response_json.get("error"):
                    raise RuntimeError("CFNEW API reported an error")
                if response_json.get("success") is False:
                    raise RuntimeError("CFNEW API reported unsuccessful config update")
            print(
                "CFNEW sync succeeded: "
                f"IPv4={counts['IPv4']}, DOMAIN={counts['DOMAIN']}, "
                f"IPv6={counts['IPv6']}, total={len(output)}"
            )
            return
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(attempt * 3)

    raise RuntimeError(f"CFNEW sync failed after 3 attempts: {last_error}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
