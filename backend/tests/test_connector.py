import importlib.util
import stat
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MODULE_PATH = Path(__file__).resolve().parents[1] / "connector.py"
spec = importlib.util.spec_from_file_location("rafa_connector", MODULE_PATH)
connector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(connector)


def test_connector_source_compiles():
    compile(MODULE_PATH.read_text(encoding="utf-8"), str(MODULE_PATH), "exec")


def test_api_origin_requires_https_except_localhost():
    assert connector.api_origin("http://127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert connector.api_origin("https://api.example.test/") == "https://api.example.test"
    with pytest.raises(SystemExit):
        connector.api_origin("http://api.example.test")


def test_local_connector_identity_file_is_owner_only(tmp_path):
    path = tmp_path / "rafa" / "identity.json"
    connector.save_config(path, {"agent_id": "test", "private_key": "local-only"})
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode == 0o600


def test_heartbeat_signature_matches_server_canonical_request(monkeypatch):
    key = Ed25519PrivateKey.generate()
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None
        def json(self):
            return {"status": "connected"}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(connector.httpx, "post", fake_post)
    result = connector.send_heartbeat("https://api.example.test", "agent-123", key, "online")
    assert result["status"] == "connected"
    path = "/api/v1/connectors/agent-123/heartbeat"
    headers = captured["headers"]
    body = captured["content"]
    canonical = "\n".join([
        "POST", path, headers["X-RAFA-Timestamp"], headers["X-RAFA-Nonce"],
        __import__("hashlib").sha256(body).hexdigest(),
    ]).encode()
    key.public_key().verify(connector.unb64(headers["X-RAFA-Signature"]), canonical)
