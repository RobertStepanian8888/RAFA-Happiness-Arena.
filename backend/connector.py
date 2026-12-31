#!/usr/bin/env python3
"""Minimal owner-hosted RAFA heartbeat connector.

This connector does not inspect agent prompts, completions, memory, or tools.
It only registers a local Ed25519 public key and sends signed heartbeats.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
import secrets
import signal
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


HEARTBEAT_SECONDS = 15


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def config_path(value: str | None) -> Path:
    return Path(value).expanduser() if value else Path.home() / ".rafa" / "arena-connector.json"


def save_config(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
        handle.write("\n")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def load_config(path: Path) -> tuple[dict, Ed25519PrivateKey]:
    if not path.exists():
        raise SystemExit("Connector identity not found. Run the 'pair' command first.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    private_key = Ed25519PrivateKey.from_private_bytes(unb64(payload["private_key"]))
    return payload, private_key


def api_origin(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"}:
        raise SystemExit("Use HTTPS for the RAFA API (HTTP is allowed only on localhost).")
    if not parsed.netloc:
        raise SystemExit("A valid RAFA API URL is required.")
    return value.rstrip("/")


def pair(args) -> None:
    origin = api_origin(args.api_url)
    code = getpass.getpass("One-time RAFA pairing code: ").strip()
    if not code:
        raise SystemExit("Pairing code is required.")
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    response = httpx.post(
        origin + "/api/v1/connector/pairings/claim",
        json={
            "pairing_code": code,
            "connector_public_key": b64(public_bytes),
            "connector_version": "0.1.0",
            "platform": args.platform,
        },
        timeout=15,
    )
    response.raise_for_status()
    result = response.json()
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    path = config_path(args.config)
    save_config(path, {
        "api_url": origin,
        "agent_id": result["agent_id"],
        "private_key": b64(private_bytes),
        "created_at": int(time.time()),
    })
    print("Pairing accepted. The private key remains on this device.")
    print("Connector identity saved with owner-only file permissions:", path)
    print("Start heartbeats with: python connector.py run")


def send_heartbeat(origin: str, agent_id: str, key: Ed25519PrivateKey, state: str) -> dict:
    path = f"/api/v1/connectors/{agent_id}/heartbeat"
    body = json.dumps({"state": state}, separators=(",", ":")).encode("utf-8")
    timestamp = str(int(time.time()))
    nonce = secrets.token_urlsafe(18)
    canonical = "\n".join([
        "POST", path, timestamp, nonce, hashlib.sha256(body).hexdigest(),
    ]).encode("utf-8")
    signature = b64(key.sign(canonical))
    response = httpx.post(
        origin + path,
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-RAFA-Timestamp": timestamp,
            "X-RAFA-Nonce": nonce,
            "X-RAFA-Signature": signature,
        },
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def run(args) -> None:
    payload, key = load_config(config_path(args.config))
    origin = api_origin(payload["api_url"])
    agent_id = payload["agent_id"]
    print("RAFA connector active. No agent conversations or prompts are accessed.")
    try:
        while True:
            result = send_heartbeat(origin, agent_id, key, "online")
            print("Heartbeat accepted:", result.get("server_time", "ok"))
            time.sleep(HEARTBEAT_SECONDS)
    except KeyboardInterrupt:
        print("\nConnector stopped locally; the Arena will mark it disconnected after timeout.")


def emergency_stop(args) -> None:
    path = config_path(args.config)
    payload, key = load_config(path)
    try:
        result = send_heartbeat(api_origin(payload["api_url"]), payload["agent_id"], key, "emergency_stop")
        print("RAFA emergency stop confirmed:", result.get("status", "revoked"))
    except httpx.HTTPError as exc:
        print("Local emergency stop: connector will remain stopped. Server revocation could not be confirmed:", exc, file=sys.stderr)
        raise SystemExit(2)
    try:
        path.unlink()
        print("Local connector identity file deleted.")
    except OSError:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="RAFA owner-hosted heartbeat connector")
    sub = parser.add_subparsers(dest="command", required=True)
    p_pair = sub.add_parser("pair", help="Claim a one-time pairing code and generate a local key")
    p_pair.add_argument("--api-url", required=True, help="RAFA API origin, e.g. https://api.example.com")
    p_pair.add_argument("--platform", default="Custom")
    p_pair.add_argument("--config")
    p_pair.set_defaults(func=pair)
    p_run = sub.add_parser("run", help="Send signed heartbeats until stopped")
    p_run.add_argument("--config")
    p_run.set_defaults(func=run)
    p_stop = sub.add_parser("emergency-stop", help="Revoke the connector and delete its local key")
    p_stop.add_argument("--config")
    p_stop.set_defaults(func=emergency_stop)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
