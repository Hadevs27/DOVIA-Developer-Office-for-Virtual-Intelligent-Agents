"""Regression tests for audit fixes (orchestrator, QA normalization, API guards)."""
from __future__ import annotations

import os

from dovia.agents import _normalize_qa_report
from dovia.schemas import QAReportSchema


def test_qa_normalizer_maps_llm_schema_variants():
    raw = {
        "verdict": "FAIL",
        "summary": "Build gagal",
        "test_results": [
            {"task": "npm run build", "status": "failed", "details": "vite: not found"},
            {"name": "lint", "outcome": "skipped"},
        ],
        "bugs": [
            {"component": "build", "issue": "vite tidak terpasang", "severity": "blocked",
             "steps": "jalankan npm run build"},
        ],
    }
    report = QAReportSchema.model_validate(_normalize_qa_report(raw))
    assert report.verdict == "fail"
    assert report.test_results[0].name == "npm run build"
    assert report.test_results[0].outcome == "fail"
    assert report.test_results[0].detail == "vite: not found"
    assert report.test_results[1].outcome == "skipped"
    assert report.bugs[0].title == "vite tidak terpasang"
    assert report.bugs[0].severity == "high"
    assert report.bugs[0].reproduction_steps == ["jalankan npm run build"]


def test_split_command_preserves_windows_backslashes_and_quotes():
    from dovia.workspace import split_command

    if os.name == "nt":
        assert split_command('"C:\\Program Files\\nodejs\\npm.cmd" test') == [
            "C:\\Program Files\\nodejs\\npm.cmd", "test",
        ]
        assert split_command("python -c \"print('ok')\"") == ["python", "-c", "print('ok')"]
    else:
        assert split_command("python -c 'print(\"ok\")'") == ["python", "-c", 'print("ok")']


def test_recalc_progress_counts_only_done(client, workspace):
    from dovia import db as db_module
    from dovia.models import Workflow
    from dovia.orchestrator import recalc_progress

    proj = client.post("/api/projects", json={"name": "Prog", "workspace_path": str(workspace)}).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Buat modul"}).json()
    session = db_module.new_session()
    try:
        wf_db = session.get(Workflow, wf["id"])
        tasks = sorted(wf_db.tasks, key=lambda t: t.order)
        assert len(tasks) >= 2
        tasks[0].status = "done"
        for task in tasks[1:]:
            task.status = "failed" if task.owner_agent != "qa" else "blocked"
        session.commit()
        expected = int(round(1 / len(tasks) * 100))
        assert recalc_progress(session, wf_db) == expected
        assert wf_db.progress < 100
    finally:
        session.close()


def test_host_header_validation_rejects_dns_rebinding(client):
    bad = client.get("/api/status", headers={"host": "evil.example"})
    assert bad.status_code == 403
    assert bad.json()["error"]["code"] == "forbidden_host"
    assert client.get("/api/status").status_code == 200


def test_gateway_install_rejects_non_string_fields(client):
    r = client.post("/api/gateway/install", json={"version": 123})
    assert r.status_code == 422


def test_cancel_closes_pending_approval(client, workspace):
    proj = client.post("/api/projects", json={"name": "Cancel", "workspace_path": str(workspace)}).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Buat API"}).json()
    pending = client.get("/api/approvals?status=pending").json()
    assert any(a["workflow_id"] == wf["id"] for a in pending)
    r = client.post(f"/api/workflows/{wf['id']}/cancel", json={})
    assert r.status_code == 200
    pending_after = client.get("/api/approvals?status=pending").json()
    assert all(a["workflow_id"] != wf["id"] for a in pending_after)


def test_resume_resets_interrupted_tasks_and_completes(client, workspace):
    from dovia import db as db_module
    from dovia.models import Workflow

    proj = client.post("/api/projects", json={
        "name": "Resume", "workspace_path": str(workspace),
        "allowed_commands": ["python -c \"print('ok')\""],
    }).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Buat modul"}).json()
    assert wf["status"] == "awaiting_approval"
    session = db_module.new_session()
    try:
        wf_db = session.get(Workflow, wf["id"])
        wf_db.status = "paused"
        wf_db.error_message = "restart"
        for task in wf_db.tasks:
            task.status = "blocked" if task.owner_agent == "qa" else "failed"
        session.commit()
    finally:
        session.close()
    r = client.post(f"/api/workflows/{wf['id']}/resume", json={})
    assert r.status_code == 200, r.text
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "completed", final.get("error_message")
    assert all(t["status"] == "done" for t in final["tasks"])
    assert final["progress"] == 100
