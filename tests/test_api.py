"""API, orchestration, approval, and security tests (DOV-025..029, DOV-050..060)."""
import json
import subprocess
from pathlib import Path


def _make_workspace(tmp_path, name="proj"):
    ws = tmp_path / name
    ws.mkdir()
    (ws / "README.md").write_text("# Proj\n", encoding="utf-8")
    return ws


def test_health_and_status(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    s = client.get("/api/status").json()
    assert s["runtime"] == "online"
    assert s["projects"] >= 1  # auto sample project
    roles = {a["role"] for a in s["agents"]}
    assert roles == {"pm", "fullstack", "qa"}


def test_create_project_and_validation(client, workspace):
    r = client.post("/api/projects", json={
        "name": "Demo", "workspace_path": str(workspace), "description": "d",
        "allowed_commands": ["python -c \"print('dovia smoke test')\""],
    })
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"] == "Demo"
    assert p["workspace_path"] == str(workspace.resolve())

    # Traversal / non-existent / home / relative paths rejected
    for bad in ["relative/path", str(workspace / "nope"), str(Path.home())]:
        r = client.post("/api/projects", json={"name": "Bad", "workspace_path": bad})
        assert r.status_code == 422, bad


def test_browse_directories_for_project_picker(client, tmp_path, isolated_env):
    root = tmp_path / "browse-picker"
    root.mkdir()
    (root / "Alpha").mkdir()
    (root / "beta").mkdir()
    (root / "my-project").mkdir()
    (root / ".hidden-folder").mkdir()
    (root / "notes.txt").write_text("not a folder", encoding="utf-8")
    inside_data = isolated_env / "inside-data"
    inside_data.mkdir(parents=True, exist_ok=True)

    r = client.get("/api/fs/directories", params={"path": str(root)})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["path"] == str(root.resolve())
    assert data["parent"] == str(root.resolve().parent)
    assert data["home"] == str(Path.home().resolve())
    assert data["selectable"] is True
    assert data["reason"] is None
    assert [d["name"] for d in data["directories"]] == ["Alpha", "beta", "my-project"]
    assert all(Path(d["path"]).is_dir() for d in data["directories"])

    # Default starts at home (listed, but home itself cannot be selected as workspace)
    home = client.get("/api/fs/directories").json()
    assert home["path"] == str(Path.home().resolve())
    assert home["selectable"] is False
    assert home["reason"]

    # Data directory and invalid paths are not selectable/listed
    inside = client.get("/api/fs/directories", params={"path": str(inside_data)}).json()
    assert inside["selectable"] is False
    assert "data directory" in inside["reason"]
    for bad in [str(root / "missing"), "relative/path"]:
        assert client.get("/api/fs/directories", params={"path": bad}).status_code == 422

    # Loopback-only + origin guard
    assert client.get("/api/fs/directories", headers={"Origin": "https://evil.example"}).status_code == 403
    from fastapi.testclient import TestClient

    remote = TestClient(client.app, client=("203.0.113.9", 50000))
    try:
        assert remote.get("/api/fs/directories").status_code == 403
    finally:
        remote.close()


def test_cross_origin_post_rejected(client, workspace):
    r = client.post(
        "/api/projects",
        json={"name": "Evil", "workspace_path": str(workspace)},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden_origin"


def test_e2e_plan_approve_complete(client, workspace):
    proj = client.post("/api/projects", json={
        "name": "E2E", "workspace_path": str(workspace),
        "allowed_commands": ["python -c \"print('dovia smoke test')\""],
    }).json()

    wf = client.post("/api/workflows?sync=true", json={
        "project_id": proj["id"], "prompt": "Validasi email, Tambahkan test",
    }).json()
    assert wf["status"] == "awaiting_approval"
    assert len(wf["tasks"]) >= 2
    assert wf["plan"]["project_brief"]
    # Dependencies reference persisted task IDs
    task_ids = {t["id"] for t in wf["tasks"]}
    for t in wf["tasks"]:
        for dep in t["dependencies"]:
            assert dep in task_ids

    approvals = client.get("/api/approvals?status=pending").json()
    assert any(a["workflow_id"] == wf["id"] for a in approvals)

    # Approve without confirmation does not mutate until server responds
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": "setuju"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "completed"

    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "completed"
    assert final["progress"] == 100
    assert final["final_summary"]
    assert all(t["status"] == "done" for t in final["tasks"])
    qa = final["qa_reports"][-1]
    assert qa["verdict"] == "pass"
    # Fullstack wrote real files inside the workspace only
    generated = list((workspace / "dovia_generated").glob("*.py"))
    assert generated, "expected generated implementation files"
    # Events persisted before broadcast
    ev_types = {e["type"] for e in client.get(f"/api/workflows/{wf['id']}/events").json()}
    assert {"workflow.status_changed", "approval.required", "qa.completed", "workflow.completed"} <= ev_types


def test_qa_failure_blocks_after_fix_cycles(client, workspace):
    proj = client.post("/api/projects", json={
        "name": "Failing", "workspace_path": str(workspace),
        "allowed_commands": ["python -c \"import sys; sys.exit(1)\""],
    }).json()
    wf = client.post("/api/workflows?sync=true", json={
        "project_id": proj["id"], "prompt": "Fitur yang testnya gagal",
    }).json()
    assert wf["status"] == "awaiting_approval"
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": ""})
    assert r.status_code == 200
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "blocked"
    last_qa = final["qa_reports"][-1]
    assert last_qa["verdict"] == "fail"
    assert last_qa["bugs"]
    # Iteration bounded by qa_max_fix_cycles
    assert final["iteration"] <= 3


def test_revise_and_reject(client, workspace):
    proj = client.post("/api/projects", json={"name": "Rev", "workspace_path": str(workspace)}).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Buat API"}).json()
    assert wf["status"] == "awaiting_approval"

    # Wrong state transitions blocked
    assert client.post(f"/api/workflows/{wf['id']}/resume", json={}).status_code == 409
    assert client.post(f"/api/workflows/{wf['id']}/pause", json={}).status_code == 409

    r = client.post(f"/api/workflows/{wf['id']}/revise", json={"note": "pecah jadi dua task"})
    assert r.status_code == 200
    # Give background planning thread time to complete
    import time
    for _ in range(50):
        cur = client.get(f"/api/workflows/{wf['id']}").json()
        if cur["status"] == "awaiting_approval":
            break
        time.sleep(0.1)
    cur = client.get(f"/api/workflows/{wf['id']}").json()
    assert cur["status"] == "awaiting_approval"
    assert "Revisi pengguna" in cur["prompt"]

    r = client.post(f"/api/workflows/{wf['id']}/reject", json={"note": "tidak sesuai"})
    assert r.status_code == 200
    assert client.get(f"/api/workflows/{wf['id']}").json()["status"] == "cancelled"
    # Cancelled is terminal
    assert client.post(f"/api/workflows/{wf['id']}/cancel", json={}).status_code == 409


def test_task_qa_usage_artifact_endpoints(client, workspace):
    proj = client.post("/api/projects", json={"name": "EP", "workspace_path": str(workspace)}).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Buat modul"}).json()
    client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": ""})

    tasks = client.get(f"/api/tasks?workflow_id={wf['id']}").json()
    assert tasks and client.get(f"/api/tasks/{tasks[0]['id']}").status_code == 200
    assert client.get("/api/tasks/nope").status_code == 404

    final = client.get(f"/api/workflows/{wf['id']}").json()
    report_id = final["qa_reports"][-1]["id"]
    rep = client.get(f"/api/qa/reports/{report_id}").json()
    assert rep["verdict"] == "pass"
    usage = client.get("/api/usage").json()
    assert usage["records"] >= 1
    arts = client.get(f"/api/artifacts?workflow_id={wf['id']}").json()
    assert arts

    files = client.get(f"/api/projects/{proj['id']}/files").json()["files"]
    assert any("dovia_generated" in f["path"] for f in files)
    diff = client.get(f"/api/projects/{proj['id']}/diff").json()
    assert isinstance(diff["diffs"], list)
    assert client.get(f"/api/projects/{proj['id']}/git").json()["is_repo"] in (True, False)


def test_agent_and_provider_config(client, monkeypatch):
    agents = client.get("/api/agents").json()
    assert any(a["role"] == "pm" for a in agents)
    r = client.patch("/api/agents/pm/config", json={"temperature": 0.5, "parameters": {"temperature": 0.5}, "model": "demo-local"})
    assert r.status_code == 200

    providers = client.get("/api/providers").json()
    assert any(p["type"] == "demo" for p in providers)
    r = client.post("/api/providers", json={"type": "direct", "name": "OpenAI", "endpoint": "https://api.openai.com/v1", "api_key": "sk-test-secret"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["has_credential"] is True
    # Secret is not stored in DB and not returned by API
    assert "sk-test-secret" not in str(client.get("/api/providers").json())
    test = client.post(f"/api/providers/{pid}/test", json={}).json()
    assert test["ok"] is False  # no network / invalid key, but returns structured error
    assert test["code"] in ("auth_error", "connection_error", "timeout", "error", "bad_request")


def test_websocket_events_stream(client, workspace):
    proj = client.post("/api/projects", json={"name": "WS", "workspace_path": str(workspace)}).json()
    with client.websocket_connect("/ws/events") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "ws.connected"
        client.post("/api/workflows", json={"project_id": proj["id"], "prompt": "Event test"})
        # Wait for created/planning events published via event bus
        seen = set()
        import time
        deadline = time.time() + 8
        while time.time() < deadline and "approval.required" not in seen:
            msg = ws.receive_json()
            seen.add(msg.get("type"))
        assert "approval.required" in seen, seen


def test_frontend_assets_served(client):
    assert client.get("/").status_code == 200
    assert "DOVIA" in client.get("/").text
    for path in ["/js/app.js", "/js/api.js", "/js/router.js", "/js/ws.js",
                 "/css/app.css", "/css/fonts.css", "/vendor/lucide.min.js", "/vendor/tailwind.min.js"]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert len(r.content) > 100, path


def test_project_detect_stack_presets_and_guards(client, tmp_path):
    react = tmp_path / "web-react"
    react.mkdir()
    (react / "package.json").write_text(json.dumps({
        "scripts": {"test": "vitest run", "build": "vite build", "lint": "eslint ."},
        "dependencies": {"react": "^18", "react-dom": "^18"},
        "devDependencies": {"vite": "^5"},
    }), encoding="utf-8")

    flutter = tmp_path / "mobile-flutter"
    flutter.mkdir()
    (flutter / "pubspec.yaml").write_text("name: demo\ndependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8")

    tauri = tmp_path / "desktop-tauri"
    (tauri / "src-tauri").mkdir(parents=True)
    (tauri / "package.json").write_text(json.dumps({
        "scripts": {"test": "vitest run", "build": "vite build"},
        "devDependencies": {"vite": "^5", "@tauri-apps/cli": "^2"},
    }), encoding="utf-8")
    (tauri / "src-tauri" / "Cargo.toml").write_text("[package]\nname = 'demo'\n", encoding="utf-8")

    fastapi = tmp_path / "web-fastapi"
    (fastapi / "tests").mkdir(parents=True)
    (fastapi / "pyproject.toml").write_text("[project]\nname='demo'\ndependencies=['fastapi','pytest']\n", encoding="utf-8")
    (fastapi / "tests" / "test_app.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

    empty = tmp_path / "empty-project"
    empty.mkdir()

    web = client.get("/api/fs/project-detect", params={"path": str(react)}).json()
    assert web["path"] == str(react.resolve())
    assert web["platform"] == "web" and web["stack"] == "React + Vite"
    assert web["suggested_commands"][:3] == ["npm install", "npm test", "npm run build"]
    assert any(p["id"] == "mobile-flutter" and p["platform"] == "mobile" for p in web["presets"])
    assert any(p["id"] == "desktop-tauri" and p["platform"] == "desktop" for p in web["presets"])

    mob = client.get("/api/fs/project-detect", params={"path": str(flutter)}).json()
    assert mob["platform"] == "mobile" and mob["stack"] == "Flutter / Dart"
    assert mob["suggested_commands"] == ["flutter test", "flutter analyze"]

    desk = client.get("/api/fs/project-detect", params={"path": str(tauri)}).json()
    assert desk["platform"] == "desktop" and desk["stack"] == "Tauri / Rust Desktop"
    assert "cargo test --manifest-path src-tauri/Cargo.toml" in desk["suggested_commands"]
    assert "npm test" in desk["suggested_commands"]

    api = client.get("/api/fs/project-detect", params={"path": str(fastapi)}).json()
    assert api["platform"] == "web" and api["stack"] == "Python · FastAPI"
    assert api["suggested_commands"] == ["python -m pytest -q"]

    unknown = client.get("/api/fs/project-detect", params={"path": str(empty)}).json()
    assert unknown["stack"] == "" and unknown["platform"] == "unknown"
    assert unknown["hints"]

    assert client.get("/api/fs/project-detect", params={"path": str(tmp_path / "missing")}).status_code == 422
    assert client.get("/api/fs/project-detect", params={"path": "relative"}).status_code == 422
    assert client.get("/api/fs/project-detect", params={"path": str(react)},
                      headers={"Origin": "https://evil.example"}).status_code == 403


def test_git_checkpoint_api_excludes_secrets(client, workspace):
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.email", "dovia@test.local"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.name", "DOVIA Test"], cwd=workspace, check=True)
    (workspace / "app.py").write_text("print('checkpoint')\n", encoding="utf-8")
    (workspace / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
    proj = client.post("/api/projects", json={
        "name": "GitProject", "workspace_path": str(workspace),
    }).json()

    res = client.post(f"/api/projects/{proj['id']}/git/commit", json={"message": "chore: checkpoint"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["committed"] is True
    assert "app.py" in body["files"] and ".env" not in body["files"]
    committed = subprocess.run(
        ["git", "show", "--name-only", "--pretty=format:", "HEAD"],
        cwd=workspace, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    assert "app.py" in committed and ".env" not in committed
    status = client.get(f"/api/projects/{proj['id']}/git").json()
    assert any(".env" in c for c in status["changes"])

    again = client.post(f"/api/projects/{proj['id']}/git/commit", json={"message": "lagi"}).json()
    assert again["committed"] is False and again["reason"] == "no_changes"
    assert client.post(f"/api/projects/{proj['id']}/git/commit", json={"message": ""}).status_code == 422
