"""Regression tests for 9Router compatibility fixes (stream=false, SSE, model validation)."""
import json

import httpx
import pytest

from dovia.models import ProviderConfig
from dovia.providers.adapters import (
    OpenAICompatibleProvider,
    _map_status,
    _parse_sse_completion,
    _post_json,
)
from dovia.providers.base import LLMRequest, ProviderError
from dovia.providers.manager import ProviderManager, normalize_provider_type


def test_sse_completion_is_reassembled():
    sse = (
        'data: {"id":"x","model":"gemini-3.5-flash-lite","choices":[{"index":0,"delta":{"role":"assistant"}}]}\n\n'
        'data: {"id":"x","model":"gemini-3.5-flash-lite","choices":[{"index":0,"delta":{"content":"po"}}]}\n\n'
        'data: {"id":"x","model":"gemini-3.5-flash-lite","choices":[{"index":0,"delta":{"content":"ng"}}],'
        '"usage":{"prompt_tokens":3,"completion_tokens":1}}\n\n'
        "data: [DONE]\n\n"
    )
    data = _parse_sse_completion(sse)
    assert data["model"] == "gemini-3.5-flash-lite"
    assert data["choices"][0]["message"]["content"] == "pong"
    assert data["usage"]["prompt_tokens"] == 3


def test_post_json_accepts_sse_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=b'data: {"model":"m","choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n',
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        data = _post_json(client, "http://x/v1/chat/completions", {}, {}, "9router")
    assert data["choices"][0]["message"]["content"] == "ok"


def test_openai_compatible_sends_stream_false(monkeypatch):
    seen = {}

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json=None, headers=None):
            seen["body"] = json
            return httpx.Response(200, json={
                "model": json["model"],
                "choices": [{"message": {"content": "pong"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            })

    monkeypatch.setattr("dovia.providers.adapters.httpx.Client", lambda *a, **k: _FakeClient())
    provider = OpenAICompatibleProvider("p1", "9router", "http://127.0.0.1:20128/v1", "key")
    resp = provider.generate(LLMRequest(model="gemini/gemini-3.5-flash-lite", messages=[{"role": "user", "content": "ping"}]))
    assert seen["body"]["stream"] is False
    assert resp.text == "pong"


def test_upstream_error_detail_is_preserved():
    body = json.dumps({"error": {"message": "Upstream request failed: Model is unavailable."}})
    err = _map_status(400, "9router", body)
    assert err.code == "bad_request"
    assert "Model is unavailable." in err.message
    retired = _map_status(410, "9router", json.dumps({"error": "qwen3.5 was retired"}))
    assert retired.code == "model_not_found"
    assert "retired" in retired.message


def test_resolve_model_ignores_stale_demo_model_and_validates_9router_cache(isolated_env):
    mgr = ProviderManager()
    cfg = ProviderConfig(
        id="P9", type="9router", name="9Router", endpoint="http://127.0.0.1:20128/v1",
        default_model="", models_cache=["auto", "gemini/gemini-3.5-flash-lite"], local_models=[],
        enabled=True,
    )
    assert normalize_provider_type(cfg.type) == "9router"
    with pytest.raises(ProviderError) as exc:
        mgr.resolve_model(cfg, "demo-local")
    assert exc.value.code == "config_error"
    with pytest.raises(ProviderError) as exc2:
        mgr.resolve_model(cfg, "not-in-list")
    assert exc2.value.code == "model_not_found"
    cfg.default_model = "auto"
    assert mgr.resolve_model(cfg, "demo-local") == "auto"
    assert mgr.resolve_model(cfg, "") == "auto"


def test_patch_agent_clears_stale_demo_model_and_rejects_unknown_9router_model(client, isolated_env):
    from dovia.db import new_session

    prov = client.post("/api/providers", json={
        "type": "9router", "name": "9Router", "endpoint": "http://127.0.0.1:20128/v1",
        "default_model": "auto", "enabled": True,
    }).json()
    with new_session() as db:
        row = db.get(ProviderConfig, prov["id"])
        row.models_cache = ["auto", "gemini/gemini-3.5-flash-lite"]
        db.commit()

    r = client.patch("/api/agents/pm/config", json={"provider_id": prov["id"], "model": "demo-local"})
    assert r.status_code == 200, r.text
    assert r.json()["model"] == ""  # stale demo override cleared -> inherits provider default

    r = client.patch("/api/agents/pm/config", json={"provider_id": prov["id"], "model": "tidak-ada"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "model_not_found"

    r = client.patch("/api/agents/pm/config", json={"provider_id": prov["id"], "model": "gemini/gemini-3.5-flash-lite"})
    assert r.status_code == 200
    assert r.json()["model"] == "gemini/gemini-3.5-flash-lite"


def test_custom_system_prompt_keeps_json_output_contract():
    from dovia.agents import PM_JSON_SCHEMA, PM_SYSTEM_PROMPT, _agent_prompt
    from dovia.models import AgentConfig

    cfg = AgentConfig(role="pm", prompt="Kamu PM yang teliti.")
    prompt = _agent_prompt(cfg, PM_SYSTEM_PROMPT, "pm")
    assert "Kamu PM yang teliti." in prompt
    assert PM_JSON_SCHEMA in prompt
    # Default prompt itself already carries the schema.
    assert PM_JSON_SCHEMA in _agent_prompt(AgentConfig(role="pm", prompt=""), PM_SYSTEM_PROMPT, "pm")


def test_pm_plan_normalizes_aliases_and_repairs_invalid_output(client, isolated_env, monkeypatch):
    from dovia import agents as agents_mod
    from dovia.agents import _normalize_pm_plan, run_pm_plan
    from dovia.db import new_session
    from dovia.models import Project, Workflow
    from dovia.providers.base import LLMResponse

    normalized = _normalize_pm_plan({"project": "LP", "task_list": [{"title": "t"}], "goals": ["g"]})
    assert normalized["project_brief"] == "LP"
    assert normalized["tasks"] == [{"title": "t"}]
    assert normalized["requirements"] == ["g"]
    assert normalized["risks"] == []

    calls = []

    def fake_generate(self, db, agent_cfg, request, **kwargs):
        calls.append(request)
        if len(calls) == 1:
            return LLMResponse(text='{"foo": "bar"}', model="m", provider="p")  # missing project_brief
        return LLMResponse(
            text='{"project_brief": "Landing page", "requirements": ["hero"], "tasks": [], "risks": []}',
            model="m", provider="p",
        )

    monkeypatch.setattr(agents_mod.ProviderManager, "generate", fake_generate)
    with new_session() as db:
        project = db.query(Project).first()
        wf = Workflow(project_id=project.id, prompt="Buatkan landing page", status="planning")
        db.add(wf)
        db.commit()
        db.refresh(wf)
        plan = run_pm_plan(db, agents_mod.ProviderManager(), wf, project)
    assert plan.project_brief == "Landing page"
    assert len(calls) == 2
    repair_messages = calls[1].messages
    assert any("tidak valid" in m["content"] and "project_brief" in m["content"] for m in repair_messages)


def test_agents_api_exposes_default_prompt(client):
    agents = client.get("/api/agents").json()
    pm = next(a for a in agents if a["role"] == "pm")
    assert "project_brief" in pm["default_prompt"]
    assert "project_brief" in pm["output_contract"]
