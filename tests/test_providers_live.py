"""Live provider integration tests over real localhost HTTP (DOV-031/032/033/036/039/113).

A fake OpenAI-compatible / Ollama server runs on an ephemeral loopback port, so the
real httpx adapters, retry logic, auth errors, and 9Router→Direct fallback policy are
exercised end-to-end without external credentials.
"""
import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence test output
        pass

    def _send(self, status, payload):
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        srv = self.server
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        srv.requests.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if srv.fail_status:
            self._send(srv.fail_status, {"error": {"message": f"simulated {srv.fail_status}"}})
            return
        if srv.expected_key and self.headers.get("Authorization") != f"Bearer {srv.expected_key}":
            self._send(401, {"error": {"message": "invalid api key"}})
            return
        if self.path.endswith("/api/chat"):
            self._send(200, {"model": body.get("model", "ollama-model"),
                             "message": {"content": srv.reply(body)}, "prompt_eval_count": 5, "eval_count": 7})
            return
        self._send(200, {
            "model": body.get("model", "model"),
            "choices": [{"message": {"content": srv.reply(body)}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 13},
        })


def _reply(body):
    system = " ".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "system")
    user = " ".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "user")
    if "PM Agent" in system or "project_brief" in system:
        return json.dumps({
            "project_brief": "Live fallback plan",
            "requirements": ["Satu kebutuhan"],
            "tasks": [{
                "title": "Implementasi fitur live",
                "description": user[:120],
                "owner_agent": "fullstack",
                "priority": "high",
                "dependencies": [],
                "acceptance_criteria": ["Fitur berfungsi"],
            }],
            "risks": [],
        })
    return "pong-live"


@contextmanager
def fake_llm(*, fail_status=0, expected_key=None, reply=_reply):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    srv.fail_status = fail_status
    srv.expected_key = expected_key
    srv.reply = reply
    srv.requests = []
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=3)


def _add_provider(client, type_, name, endpoint, api_key=None):
    return client.post("/api/providers", json={
        "type": type_, "name": name, "endpoint": endpoint, "api_key": api_key, "enabled": True,
    }).json()


def test_direct_provider_live_and_auth_error(client):
    with fake_llm(expected_key="sk-live-secret") as (srv, url):
        good = _add_provider(client, "direct", "FakeDirect", f"{url}/v1", "sk-live-secret")
        res = client.post(f"/api/providers/{good['id']}/test", json={}).json()
        assert res["ok"] is True, res
        assert srv.requests[-1]["auth"] == "Bearer sk-live-secret"

        bad = _add_provider(client, "direct", "BadKey", f"{url}/v1", "wrong-key")
        res = client.post(f"/api/providers/{bad['id']}/test", json={}).json()
        assert res["ok"] is False and res["code"] == "auth_error"
        # No retry storm on auth errors: exactly one request for the failed test
        before = len(srv.requests)
        client.post(f"/api/providers/{bad['id']}/test", json={})
        assert len(srv.requests) == before + 1


def test_ollama_provider_live(client):
    with fake_llm() as (srv, url):
        prov = _add_provider(client, "ollama", "FakeOllama", url)
        res = client.post(f"/api/providers/{prov['id']}/test", json={}).json()
        assert res["ok"] is True, res
        assert res["provider"] == "ollama"
        assert srv.requests[-1]["path"] == "/api/chat"


def _configure_pm(client, provider_id, model, profile=None, policy=None):
    params = {"temperature": 0.2}
    if profile:
        params["direct_model"] = profile
    r = client.patch("/api/agents/pm/config", json={
        "provider_id": provider_id, "model": model, "parameters": params,
    })
    assert r.status_code == 200, r.text


def _project(client, workspace, data_policy="local_first"):
    return client.post("/api/projects", json={
        "name": "LiveProvider", "workspace_path": str(workspace), "data_policy": data_policy,
    }).json()


def test_9router_retry_then_direct_fallback(client, workspace, monkeypatch):
    from dovia.config import get_settings

    monkeypatch.setenv("DOVIA_DIRECT_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_ATTEMPTS", "1")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_BACKOFF_SECONDS", "0.01")
    get_settings.cache_clear()

    with fake_llm(fail_status=503) as (gw, gw_url), fake_llm(expected_key="sk-direct") as (direct, d_url):
        router = _add_provider(client, "9router", "Gateway", f"{gw_url}/v1", "router-key")
        _add_provider(client, "direct", "Direct", f"{d_url}/v1", "sk-direct")
        _configure_pm(client, router["id"], "router-model", profile="direct-model")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Fallback test"}).json()
        assert wf["status"] == "awaiting_approval", wf.get("error_message")
        assert wf["plan"]["project_brief"] == "Live fallback plan"
        # Gateway retried once (1 + 1 attempts), then fallback direct provider used
        assert len(gw.requests) == 2
        assert len(direct.requests) == 1
        assert direct.requests[0]["body"]["model"] == "direct-model"
        assert direct.requests[0]["auth"] == "Bearer sk-direct"
        usage = client.get("/api/usage").json()
        assert usage["records"] >= 1
        get_settings.cache_clear()


def test_9router_failure_without_fallback_fails(client, workspace, monkeypatch):
    from dovia.config import get_settings

    monkeypatch.setenv("DOVIA_DIRECT_FALLBACK_ENABLED", "false")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_ATTEMPTS", "0")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_BACKOFF_SECONDS", "0.01")
    get_settings.cache_clear()
    with fake_llm(fail_status=503) as (gw, gw_url), fake_llm() as (direct, d_url):
        router = _add_provider(client, "9router", "Gateway2", f"{gw_url}/v1")
        _add_provider(client, "direct", "Direct2", f"{d_url}/v1", "sk-direct")
        _configure_pm(client, router["id"], "router-model", profile="direct-model")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "No fallback"}).json()
        assert wf["status"] == "failed"
        assert "PM gagal" in (wf["error_message"] or "")
        assert len(direct.requests) == 0
    get_settings.cache_clear()


def test_invalid_gateway_key_does_not_fallback(client, workspace, monkeypatch):
    from dovia.config import get_settings

    monkeypatch.setenv("DOVIA_DIRECT_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_ATTEMPTS", "2")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_BACKOFF_SECONDS", "0.01")
    get_settings.cache_clear()
    with fake_llm(expected_key="right-key") as (gw, gw_url), fake_llm() as (direct, d_url):
        router = _add_provider(client, "9router", "Gateway3", f"{gw_url}/v1", "wrong-key")
        _add_provider(client, "direct", "Direct3", f"{d_url}/v1", "sk-direct")
        _configure_pm(client, router["id"], "router-model", profile="direct-model")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Bad key"}).json()
        assert wf["status"] == "failed"
        assert len(gw.requests) == 1  # no retry on auth error
        assert len(direct.requests) == 0  # no silent fallback on invalid credential
    get_settings.cache_clear()


def test_local_only_policy_blocks_cloud_provider(client, workspace):
    with fake_llm() as (gw, gw_url):
        router = _add_provider(client, "9router", "Gateway4", f"{gw_url}/v1")
        _configure_pm(client, router["id"], "router-model")
        proj = _project(client, workspace, data_policy="local_only")
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Local only"}).json()
        assert wf["status"] == "failed"
        assert len(gw.requests) == 0


def test_ollama_adapter_used_by_agent(client, workspace):
    with fake_llm() as (ollama, url):
        prov = _add_provider(client, "ollama", "LocalOllama", url)
        _configure_pm(client, prov["id"], "llama3.1")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Ollama plan"}).json()
        assert wf["status"] == "awaiting_approval", wf.get("error_message")
        assert ollama.requests[-1]["path"] == "/api/chat"
        assert ollama.requests[-1]["body"]["model"] == "llama3.1"


def test_429_bounded_retry_then_fail(client, workspace, monkeypatch):
    from dovia.config import get_settings

    monkeypatch.setenv("DOVIA_DIRECT_FALLBACK_ENABLED", "false")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_ATTEMPTS", "2")
    monkeypatch.setenv("DOVIA_PROVIDER_RETRY_BACKOFF_SECONDS", "0.01")
    get_settings.cache_clear()
    with fake_llm(fail_status=429) as (gw, gw_url):
        router = _add_provider(client, "9router", "Gateway429", f"{gw_url}/v1")
        _configure_pm(client, router["id"], "router-model")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "429"}).json()
        assert wf["status"] == "failed"
        assert len(gw.requests) == 3  # 1 initial + 2 bounded retries, no infinite loop
    get_settings.cache_clear()


def test_direct_connection_error_and_ollama_offline_are_structured(client):
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    closed = f"http://127.0.0.1:{port}"
    direct = _add_provider(client, "direct", "ClosedDirect", f"{closed}/v1", "sk-x")
    res = client.post(f"/api/providers/{direct['id']}/test", json={}).json()
    assert res["ok"] is False and res["code"] == "connection_error"
    ollama = _add_provider(client, "ollama", "ClosedOllama", closed)
    res = client.post(f"/api/providers/{ollama['id']}/test", json={}).json()
    assert res["ok"] is False and res["code"] == "local_provider_unavailable"
