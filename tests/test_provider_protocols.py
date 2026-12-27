"""Provider protocol and flow tests for OpenAI-compatible, 9Router, Anthropic, Gemini, Ollama.

Uses real loopback HTTP fake servers so adapters, model discovery, default
inheritance, auth handling, and policy checks run over actual HTTP.
"""
from __future__ import annotations

import json
import os
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _plan_json() -> str:
    return json.dumps({
        "project_brief": "Protocol plan",
        "requirements": ["Satu kebutuhan"],
        "tasks": [{
            "title": "Implementasi fitur protokol",
            "description": "Buat file hasil implementasi",
            "owner_agent": "fullstack",
            "priority": "high",
            "dependencies": [],
            "acceptance_criteria": ["File dibuat"],
        }],
        "risks": [],
    })


def _agent_reply(system: str) -> str:
    if "PM Agent" in system or "project_brief" in system:
        return _plan_json()
    if "Fullstack Agent" in system:
        return json.dumps({
            "summary": "Implementasi protokol selesai",
            "files": [{"path": "dovia_generated/protocol.txt", "content": "ok\n"}],
            "known_limitations": [],
        })
    if "QA Agent" in system:
        return json.dumps({
            "verdict": "pass", "summary": "OK", "test_results": [], "bugs": [], "recommendation": "Lanjut",
        })
    return "pong-live"


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, payload):
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _authorized(self, srv) -> bool:
        mode = srv.mode
        if not srv.expected_key:
            return True
        if mode in ("openai", "9router"):
            return self.headers.get("Authorization") == f"Bearer {srv.expected_key}"
        if mode == "anthropic":
            return (
                self.headers.get("x-api-key") == srv.expected_key
                and self.headers.get("anthropic-version") == "2023-06-01"
            )
        if mode == "gemini":
            return self.headers.get("x-goog-api-key") == srv.expected_key
        return True

    def do_GET(self):
        srv = self.server
        path = self.path.split("?", 1)[0]
        srv.requests.append({"method": "GET", "path": path, "headers": dict(self.headers), "body": None})
        if not self._authorized(srv):
            self._send(401, {"error": {"message": "invalid api key"}})
            return
        if srv.mode in ("openai", "9router") and path.endswith("/models"):
            self._send(200, {"data": [{"id": m} for m in srv.models]})
            return
        if srv.mode == "anthropic" and path.endswith("/models"):
            self._send(200, {"data": [{"id": m} for m in srv.models], "has_more": False})
            return
        if srv.mode == "gemini" and path.endswith("/models"):
            self._send(200, {"models": [
                {"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]} for m in srv.models
            ]})
            return
        if srv.mode == "ollama" and path.endswith("/api/tags"):
            self._send(200, {"models": [{"name": m} for m in srv.models]})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        srv = self.server
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        path = self.path.split("?", 1)[0]
        srv.requests.append({"method": "POST", "path": path, "headers": dict(self.headers), "body": body})
        if not self._authorized(srv):
            self._send(401, {"error": {"message": "invalid api key"}})
            return

        if srv.mode in ("openai", "9router"):
            system = "\n".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "system")
            reply_fn = getattr(srv, "reply_fn", None)
            reply = reply_fn(body) if reply_fn else _agent_reply(system)
            self._send(200, {
                "model": body.get("model", "model"),
                "choices": [{"message": {"content": reply}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 13},
            })
            return
        if srv.mode == "ollama":
            system = "\n".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "system")
            self._send(200, {
                "model": body.get("model", "ollama-model"),
                "message": {"content": _agent_reply(system)},
                "prompt_eval_count": 5, "eval_count": 7,
            })
            return
        if srv.mode == "anthropic":
            reply = _agent_reply(str(body.get("system", "")))
            self._send(200, {
                "model": body.get("model", "claude-model"),
                "content": [{"type": "text", "text": reply}],
                "usage": {"input_tokens": 17, "output_tokens": 19},
            })
            return
        if srv.mode == "gemini":
            parts = (body.get("systemInstruction") or {}).get("parts", [])
            system = "\n".join(str(p.get("text", "")) for p in parts)
            reply = _agent_reply(system)
            model = path.split("/models/", 1)[-1].split(":", 1)[0]
            self._send(200, {
                "modelVersion": model,
                "candidates": [{"content": {"parts": [{"text": reply}]}}],
                "usageMetadata": {"promptTokenCount": 23, "candidatesTokenCount": 29},
            })
            return
        self._send(404, {"error": "not found"})


@contextmanager
def fake_provider(mode: str, *, models: list[str], expected_key: str | None = None, reply_fn=None):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    srv.mode = mode
    srv.models = models
    srv.expected_key = expected_key
    srv.requests = []
    srv.reply_fn = reply_fn
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=3)


def _add_provider(client, type_, name, endpoint, api_key=None, default_model=""):
    r = client.post("/api/providers", json={
        "type": type_, "name": name, "endpoint": endpoint, "api_key": api_key,
        "default_model": default_model, "enabled": True,
    })
    assert r.status_code == 201, r.text
    return r.json()


def _configure_agents(client, provider_id, model=""):
    for role in ("pm", "fullstack", "qa"):
        r = client.patch(f"/api/agents/{role}/config", json={
            "provider_id": provider_id, "model": model,
            "parameters": {"temperature": 0.2},
        })
        assert r.status_code == 200, r.text


def _project(client, workspace, policy="local_first"):
    r = client.post("/api/projects", json={
        "name": "ProtocolProject", "workspace_path": str(workspace), "data_policy": policy,
    })
    assert r.status_code == 201, r.text
    return r.json()


def _run_full_workflow(client, project_id):
    wf = client.post("/api/workflows?sync=true", json={
        "project_id": project_id, "prompt": "Bangun fitur protokol",
    }).json()
    assert wf["status"] == "awaiting_approval", wf.get("error_message")
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": ""})
    assert r.status_code == 200, r.text
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "completed", final.get("error_message")
    return final


def test_openai_compatible_discovery_default_and_secret(client, workspace):
    with fake_provider("openai", models=["gpt-test", "gpt-mini"], expected_key="sk-openai") as (srv, url):
        prov = _add_provider(client, "openai_compatible", "NusaGate", f"{url}/v1", "sk-openai")
        assert prov["type"] == "direct"
        found = client.post(f"/api/providers/{prov['id']}/discover", json={})
        assert found.status_code == 200, found.text
        body = found.json()
        assert body["models"] == ["gpt-mini", "gpt-test"]
        assert body["default_model"] == ""  # ambiguous list: not guessed
        cached = client.get(f"/api/providers/{prov['id']}/models").json()
        assert cached["models_count"] == 2
        assert "sk-openai" not in str(client.get("/api/providers").json())

        r = client.patch(f"/api/providers/{prov['id']}", json={"default_model": "gpt-test"})
        assert r.status_code == 200 and r.json()["default_model"] == "gpt-test"
        _configure_agents(client, prov["id"], model="")
        proj = _project(client, workspace)
        final = _run_full_workflow(client, proj["id"])
        assert final["qa_reports"][-1]["verdict"] == "pass"
        posts = [q for q in srv.requests if q["method"] == "POST"]
        assert len(posts) >= 3
        assert all(q["body"]["model"] == "gpt-test" for q in posts)
        assert all(q["headers"].get("Authorization") == "Bearer sk-openai" for q in posts)
        usage = client.get("/api/usage").json()
        assert usage["records"] >= 3


def test_fullstack_reads_context_applies_minimal_edits_and_hides_secrets(client, workspace):
    (workspace / "app.py").write_text(
        'def greet(name: str) -> str:\n    return f"Halo, {name}!"\n', encoding="utf-8"
    )
    (workspace / ".env").write_text("API_KEY=super-secret-value\n", encoding="utf-8")
    captured: dict[str, str] = {}

    def reply(body):
        system = "\n".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "system")
        user = "\n".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "user")
        if "PM Agent" in system or "project_brief" in system:
            return json.dumps({
                "project_brief": "Ubah sapaan",
                "requirements": ["Ganti Halo menjadi Hello"],
                "tasks": [{
                    "title": "Perbarui greet di app.py",
                    "description": "Ubah teks sapaan Halo menjadi Hello",
                    "owner_agent": "fullstack",
                    "priority": "high",
                    "dependencies": [],
                    "acceptance_criteria": ["app.py berisi Hello"],
                }],
                "risks": [],
            })
        if "Fullstack Agent" in system:
            captured["fullstack"] = user
            return json.dumps({
                "summary": "Ganti sapaan menjadi Hello",
                "edits": [{"path": "app.py", "old": "Halo, {name}!", "new": "Hello, {name}!"}],
                "known_limitations": [],
            })
        if "QA Agent" in system:
            return json.dumps({
                "verdict": "pass", "summary": "OK", "test_results": [], "bugs": [], "recommendation": "Lanjut",
            })
        return "pong"

    check_cmd = "python -c \"assert 'Hello' in open('app.py').read()\""
    with fake_provider("openai", models=["m-edit"], reply_fn=reply) as (srv, url):
        prov = _add_provider(client, "openai_compatible", "EditProvider", f"{url}/v1", "sk-edit")
        r = client.patch(f"/api/providers/{prov['id']}", json={"default_model": "m-edit"})
        assert r.status_code == 200
        _configure_agents(client, prov["id"], model="")
        proj = client.post("/api/projects", json={
            "name": "EditProject", "workspace_path": str(workspace), "stack": "Python",
            "allowed_commands": [check_cmd],
        }).json()
        final = _run_full_workflow(client, proj["id"])
        assert final["qa_reports"][-1]["verdict"] == "pass"
        assert (workspace / "app.py").read_text(encoding="utf-8").endswith('return f"Hello, {name}!"\n')
        backups = list((workspace / ".dovia" / "backups").rglob("app.py.*.bak"))
        assert backups, "edit harus membuat backup"
        assert "def greet" in captured["fullstack"]
        assert "Halo, {name}!" in captured["fullstack"]
        assert "super-secret-value" not in captured["fullstack"]
        assert ".env" not in captured["fullstack"]
        artifacts = client.get(f"/api/artifacts?workflow_id={final['id']}").json()
        assert any(a["path_or_ref"] == "app.py" for a in artifacts)
        posts = [q for q in srv.requests if q["method"] == "POST"]
        assert len(posts) >= 3


def test_anthropic_native_full_workflow_and_auth(client, workspace):
    with fake_provider("anthropic", models=["claude-test"], expected_key="sk-ant") as (srv, url):
        prov = _add_provider(client, "anthropic", "Claude", f"{url}/v1", "sk-ant")
        found = client.post(f"/api/providers/{prov['id']}/discover", json={}).json()
        assert found["models"] == ["claude-test"]
        assert found["default_model"] == "claude-test"  # single model auto-default
        test = client.post(f"/api/providers/{prov['id']}/test", json={}).json()
        assert test["ok"] is True, test
        _configure_agents(client, prov["id"], model="")
        proj = _project(client, workspace)
        final = _run_full_workflow(client, proj["id"])
        assert final["qa_reports"][-1]["verdict"] == "pass"
        posts = [q for q in srv.requests if q["method"] == "POST"]
        assert len(posts) >= 4  # test ping + PM + fullstack + QA
        assert all(q["path"] == "/v1/messages" for q in posts)
        assert all(q["headers"].get("x-api-key") == "sk-ant" for q in posts)
        assert all(q["headers"].get("anthropic-version") == "2023-06-01" for q in posts)
        assert all(q["body"]["model"] == "claude-test" for q in posts)
        agent_posts = posts[1:]
        assert all("system" in q["body"] for q in agent_posts)
        assert all(all(m.get("role") != "system" for m in q["body"]["messages"]) for q in agent_posts)
        assert client.get("/api/usage").json()["records"] >= 3

        bad = _add_provider(client, "anthropic", "ClaudeBad", f"{url}/v1", "wrong")
        res = client.post(f"/api/providers/{bad['id']}/test", json={}).json()
        assert res["ok"] is False and res["code"] == "auth_error"


def test_gemini_native_discovery_and_agent_plan(client, workspace):
    with fake_provider("gemini", models=["gemini-test"], expected_key="AIza-test") as (srv, url):
        prov = _add_provider(client, "gemini", "Gemini", f"{url}/v1beta", "AIza-test")
        found = client.post(f"/api/providers/{prov['id']}/discover", json={}).json()
        assert found["models"] == ["gemini-test"]
        assert found["default_model"] == "gemini-test"
        test = client.post(f"/api/providers/{prov['id']}/test", json={}).json()
        assert test["ok"] is True, test
        _configure_agents(client, prov["id"], model="")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={
            "project_id": proj["id"], "prompt": "Rencana Gemini",
        }).json()
        assert wf["status"] == "awaiting_approval", wf.get("error_message")
        posts = [q for q in srv.requests if q["method"] == "POST"]
        agent_post = posts[-1]
        assert agent_post["path"] == "/v1beta/models/gemini-test:generateContent"
        assert agent_post["headers"].get("x-goog-api-key") == "AIza-test"
        assert "systemInstruction" in agent_post["body"]
        assert agent_post["body"]["generationConfig"]["responseMimeType"] == "application/json"
        assert "AIza-test" not in str(client.get("/api/providers").json())

        bad = _add_provider(client, "gemini", "GeminiBad", f"{url}/v1beta", "wrong")
        res = client.post(f"/api/providers/{bad['id']}/test", json={}).json()
        assert res["ok"] is False and res["code"] == "auth_error"


def test_9router_external_discover_combo_full_workflow_and_local_only(client, workspace, tmp_path):
    with fake_provider("9router", models=["auto", "ollama/qwen3.5"], expected_key="sk-9r") as (srv, url):
        prov = _add_provider(client, "9router", "9Router External", f"{url}/v1", "sk-9r")
        found = client.post(f"/api/providers/{prov['id']}/discover", json={}).json()
        assert found["models"] == ["auto", "ollama/qwen3.5"]
        assert found["default_model"] == "auto"  # combo/auto preferred when present
        _configure_agents(client, prov["id"], model="")
        proj = _project(client, workspace)
        final = _run_full_workflow(client, proj["id"])
        assert final["qa_reports"][-1]["verdict"] == "pass"
        posts = [q for q in srv.requests if q["method"] == "POST"]
        assert len(posts) >= 3
        assert all(q["body"]["model"] == "auto" for q in posts)
        assert all(q["headers"].get("Authorization") == "Bearer sk-9r" for q in posts)
        assert client.get("/api/usage").json()["records"] >= 3
        # External instance is never adopted/stopped by DOVIA.
        st = client.get("/api/gateway/status").json()
        assert st["ownership"] in ("external", "none")

        # local_only rejects 9Router unless the loopback model is explicitly allowlisted.
        ws2 = tmp_path / "localonly"
        ws2.mkdir()
        proj2 = _project(client, ws2, policy="local_only")
        before = len(srv.requests)
        wf = client.post("/api/workflows?sync=true", json={
            "project_id": proj2["id"], "prompt": "Lokal saja",
        }).json()
        assert wf["status"] == "failed"
        assert "local_only" in (wf.get("error_message") or "")
        assert len(srv.requests) == before

        r = client.patch(f"/api/providers/{prov['id']}", json={"local_models": ["auto"]})
        assert r.status_code == 200 and r.json()["local_models"] == ["auto"]
        wf2 = client.post("/api/workflows?sync=true", json={
            "project_id": proj2["id"], "prompt": "Lokal saja",
        }).json()
        assert wf2["status"] == "awaiting_approval", wf2.get("error_message")
        assert srv.requests[-1]["body"]["model"] == "auto"


def test_9router_discover_auth_error_and_wrong_key_test(client):
    with fake_provider("9router", models=["auto"], expected_key="right-key") as (srv, url):
        prov = _add_provider(client, "9router", "9Router Bad", f"{url}/v1", "wrong-key")
        res = client.post(f"/api/providers/{prov['id']}/discover", json={})
        assert res.status_code == 401
        assert res.json()["detail"]["code"] == "auth_error"
        test = client.post(f"/api/providers/{prov['id']}/test", json={"model": "auto"}).json()
        assert test["ok"] is False and test["code"] == "auth_error"
        # Discovery (GET) then explicit chat test (POST): each auth failure is one request.
        assert len(srv.requests) == 2


def test_ollama_model_discovery_and_default(client):
    with fake_provider("ollama", models=["llama3.1:latest"]) as (srv, url):
        prov = _add_provider(client, "ollama", "Local Ollama", url)
        found = client.post(f"/api/providers/{prov['id']}/discover", json={}).json()
        assert found["models"] == ["llama3.1:latest"]
        assert found["default_model"] == "llama3.1:latest"
        res = client.post(f"/api/providers/{prov['id']}/test", json={}).json()
        assert res["ok"] is True, res
        posts = [q for q in srv.requests if q["method"] == "POST"]
        assert posts[-1]["path"] == "/api/chat"
        assert posts[-1]["body"]["model"] == "llama3.1:latest"


def test_empty_agent_model_without_provider_default_is_structured_error(client, workspace):
    with fake_provider("openai", models=["m1", "m2"]) as (_srv, url):
        prov = _add_provider(client, "direct", "NoDefault", f"{url}/v1")
        _configure_agents(client, prov["id"], model="")
        proj = _project(client, workspace)
        wf = client.post("/api/workflows?sync=true", json={
            "project_id": proj["id"], "prompt": "Tanpa default",
        }).json()
        assert wf["status"] == "failed"
        assert "Model belum diatur" in (wf.get("error_message") or "")


def _real_router_enabled() -> bool:
    return os.environ.get("DOVIA_TEST_REAL_9ROUTER") == "1"


def test_real_9router_optional_discovery_and_chat():
    """Opt-in live check against an existing 9Router instance (never starts/stops it).

    Set DOVIA_TEST_REAL_9ROUTER=1, optionally DOVIA_TEST_9ROUTER_URL,
    DOVIA_TEST_9ROUTER_API_KEY, and DOVIA_TEST_9ROUTER_MODEL.
    """
    import pytest

    if not _real_router_enabled():
        pytest.skip("Set DOVIA_TEST_REAL_9ROUTER=1 untuk uji instance 9Router nyata")
    from dovia.providers.adapters import OpenAICompatibleProvider
    from dovia.providers.base import LLMRequest

    url = os.environ.get("DOVIA_TEST_9ROUTER_URL", "http://127.0.0.1:20128/v1")
    key = os.environ.get("DOVIA_TEST_9ROUTER_API_KEY") or None
    adapter = OpenAICompatibleProvider("real-9router", "9router", url, key, timeout=60.0)
    models = adapter.list_models()
    assert models, "9Router tidak mengembalikan daftar model"
    model = os.environ.get("DOVIA_TEST_9ROUTER_MODEL")
    if model:
        resp = adapter.generate(LLMRequest(model=model, messages=[{"role": "user", "content": "ping"}], max_tokens=8))
        assert resp.text.strip()
        assert resp.input_tokens >= 0 and resp.output_tokens >= 0
