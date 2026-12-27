"""Stage 1 reliability regression tests: persisted control, leases, rollback, QA hardening."""
from __future__ import annotations

import threading
import time

import pytest


def _plan_sync(client, workspace, *, name="Rel", commands=None):
    payload = {"name": name, "workspace_path": str(workspace)}
    if commands is not None:
        payload["allowed_commands"] = commands
    proj = client.post("/api/projects", json=payload).json()
    wf = client.post("/api/workflows?sync=true", json={
        "project_id": proj["id"], "prompt": "Buat modul uji",
    }).json()
    assert wf["status"] == "awaiting_approval"
    return proj, wf


def test_pause_request_persisted_while_lease_active(client, workspace):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    _, wf = _plan_sync(client, workspace, name="PauseLease")
    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        row.status = "implementing"
        row.run_lease_until = time.time() + 60
        row.run_started_at = time.time()
        for task in row.tasks:
            if task.owner_agent == "fullstack":
                task.status = "in_progress"
                break
        s.commit()
    finally:
        s.close()

    res = client.post(f"/api/workflows/{wf['id']}/pause", json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "implementing"
    assert body["control_action"] == "pause"
    cur = client.get(f"/api/workflows/{wf['id']}").json()
    assert cur["status"] == "implementing"
    assert cur["control_action"] == "pause"
    assert cur["run_active"] is True

    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        orchestrator._finish_control(s, row, "test_boundary")
    finally:
        s.close()

    cur = client.get(f"/api/workflows/{wf['id']}").json()
    assert cur["status"] == "paused"
    assert cur["control_action"] is None
    assert cur["run_active"] is False
    assert all(t["status"] != "in_progress" for t in cur["tasks"])


def test_cancel_active_run_survives_restart_recovery(client, workspace):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    _, wf = _plan_sync(client, workspace, name="CancelLease")
    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        row.status = "implementing"
        row.run_lease_until = time.time() + 60
        row.run_started_at = time.time()
        s.commit()
    finally:
        s.close()

    res = client.post(f"/api/workflows/{wf['id']}/cancel", json={})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "implementing"
    assert res.json()["control_action"] == "cancel"

    s = db_module.new_session()
    try:
        recovered = orchestrator.recover_interrupted_workflows(s)
    finally:
        s.close()
    assert any(item["workflow_id"] == wf["id"] and item["status"] == "cancelled" for item in recovered)
    cur = client.get(f"/api/workflows/{wf['id']}").json()
    assert cur["status"] == "cancelled"
    assert cur["control_action"] is None
    assert cur["run_active"] is False
    pending = client.get("/api/approvals?status=pending").json()
    assert all(a["workflow_id"] != wf["id"] for a in pending)


def test_running_worker_stops_on_pause_and_resumes(client, workspace, monkeypatch):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    proj, wf = _plan_sync(client, workspace, name="CoopPause")
    original = orchestrator.run_fullstack_task
    started = threading.Event()
    release = threading.Event()

    def slow_fullstack(*args, **kwargs):
        if not started.is_set():
            started.set()
            release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(orchestrator, "run_fullstack_task", slow_fullstack)
    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        orchestrator.approve_workflow(s, row, "ok")
    finally:
        s.close()
    worker = orchestrator.run_execution_in_background(wf["id"])
    assert started.wait(5), "worker did not start fullstack task"
    during = client.get(f"/api/workflows/{wf['id']}").json()
    assert during["status"] == "implementing"
    assert during["run_active"] is True

    res = client.post(f"/api/workflows/{wf['id']}/pause", json={})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "implementing"
    assert res.json()["control_action"] == "pause"
    release.set()
    worker.join(10)
    assert not worker.is_alive()
    paused = client.get(f"/api/workflows/{wf['id']}").json()
    assert paused["status"] == "paused"
    assert paused["control_action"] is None
    assert paused["run_active"] is False
    assert all(t["status"] != "in_progress" for t in paused["tasks"])
    assert not (workspace / "dovia_generated").exists()

    resumed = client.post(f"/api/workflows/{wf['id']}/resume", json={})
    assert resumed.status_code == 200, resumed.text
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "completed", final.get("error_message")
    assert (workspace / "dovia_generated").exists()
    runs = client.get(f"/api/workflows/{wf['id']}/runs").json()
    assert any(r["status"] == "paused" for r in runs)
    assert any(r["status"] == "completed" for r in runs)


def test_run_lease_prevents_double_worker(client, workspace):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    _, wf = _plan_sync(client, workspace, name="Lease")
    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        row.status = "scheduled"
        s.commit()
    finally:
        s.close()

    first = orchestrator._claim_run(wf["id"], "exec", f"exec:{wf['id']}")
    assert first
    runs = client.get(f"/api/workflows/{wf['id']}/runs").json()
    assert runs[0]["id"] == first and runs[0]["status"] == "running"
    second = orchestrator._claim_run(wf["id"], "exec", f"exec:{wf['id']}")
    assert second is None
    orchestrator._release_run(wf["id"], first)
    runs = client.get(f"/api/workflows/{wf['id']}/runs").json()
    assert runs[0]["id"] == first and runs[0]["status"] == "stopped"
    third = orchestrator._claim_run(wf["id"], "exec", f"exec:{wf['id']}")
    assert third
    orchestrator._release_run(wf["id"], third)


def test_fresh_resume_cleans_old_exec_checkpoints(client, workspace):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    _, wf = _plan_sync(client, workspace, name="FreshCP")
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": "ok"})
    assert r.status_code == 200
    assert client.get(f"/api/workflows/{wf['id']}").json()["status"] == "completed"
    base_thread = f"exec:{wf['id']}"
    saver = orchestrator.get_checkpointer()
    old_rows = saver.conn.execute(
        "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE ?", (f"{base_thread}%",)
    ).fetchall()
    assert any(tid == base_thread for (tid,) in old_rows)

    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        row.status = "failed"
        row.error_message = "simulated crash"
        s.commit()
    finally:
        s.close()

    res = client.post(f"/api/workflows/{wf['id']}/resume", json={})
    assert res.status_code == 200, res.text
    deadline = time.time() + 10
    while time.time() < deadline:
        cur = client.get(f"/api/workflows/{wf['id']}").json()
        if cur["status"] in ("completed", "blocked", "failed"):
            break
        time.sleep(0.05)
    assert cur["status"] == "completed", cur.get("error_message")

    rows = saver.conn.execute(
        "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE ?", (f"{base_thread}%",)
    ).fetchall()
    threads = {tid for (tid,) in rows}
    assert base_thread not in threads
    assert len(threads) == 1
    assert next(iter(threads)).startswith(base_thread + ":r")
    cp = client.get(f"/api/workflows/{wf['id']}/checkpoints?kind=exec").json()["checkpoints"]
    assert cp and all(item["thread_id"] == next(iter(threads)) for item in cp)


def test_qa_no_progress_stops_repeated_fix_loop(client, workspace):
    proj = client.post("/api/projects", json={
        "name": "NoProgress", "workspace_path": str(workspace),
        "allowed_commands": ["python -c \"import sys; sys.exit(1)\""],
    }).json()
    wf = client.post("/api/workflows?sync=true", json={
        "project_id": proj["id"], "prompt": "Fitur dengan test yang selalu gagal",
    }).json()
    assert wf["status"] == "awaiting_approval"
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": ""})
    assert r.status_code == 200
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "blocked"
    assert len(final["qa_reports"]) == 2
    assert "tidak menemukan kemajuan" in (final["error_message"] or "").lower()
    events = client.get(f"/api/workflows/{wf['id']}/events").json()
    errors = [e for e in events if e["type"] == "workflow.error" and e["payload"].get("code") == "blocked"]
    assert errors and "tidak menemukan kemajuan" in errors[-1]["payload"]["safe_message"].lower()


def test_workspace_transaction_rollback_and_commit(workspace):
    from dovia.workspace import WorkspaceGuard, WorkspaceTransaction

    guard = WorkspaceGuard(workspace)
    original = workspace / "a.txt"
    original.write_text("old", encoding="utf-8")
    tx = WorkspaceTransaction(guard)
    tx.capture("a.txt")
    guard.write_file("a.txt", "new", overwrite=True)
    tx.capture("nested/new.txt")
    guard.write_file("nested/new.txt", "created", overwrite=True)
    tx.rollback()
    assert original.read_text(encoding="utf-8") == "old"
    assert not (workspace / "nested" / "new.txt").exists()
    assert not list((workspace / ".dovia" / "transactions").glob("*"))

    tx2 = WorkspaceTransaction(guard)
    tx2.capture("a.txt")
    guard.write_file("a.txt", "committed", overwrite=True)
    tx2.commit()
    assert original.read_text(encoding="utf-8") == "committed"
    assert not list((workspace / ".dovia" / "transactions").glob("*"))


def test_interrupted_fullstack_task_rolls_back_files(client, workspace):
    from dovia import db as db_module
    from dovia.agents import TaskInterrupted, run_fullstack_task
    from dovia.models import Project, Workflow
    from dovia.providers import ProviderManager

    _, wf = _plan_sync(client, workspace, name="Rollback")
    s = db_module.new_session()
    try:
        wf_db = s.get(Workflow, wf["id"])
        project = s.get(Project, wf_db.project_id)
        task = next(t for t in sorted(wf_db.tasks, key=lambda t: t.order) if t.owner_agent == "fullstack")
        with pytest.raises(TaskInterrupted):
            run_fullstack_task(
                s, ProviderManager(), wf_db, project, task,
                should_stop=lambda: True,
            )
    finally:
        s.close()
    assert not (workspace / "dovia_generated").exists()


def test_workflow_deadline_marks_failed(client, workspace, monkeypatch):
    from dovia import db as db_module
    from dovia import orchestrator
    from dovia.models import Workflow

    _, wf = _plan_sync(client, workspace, name="Deadline")

    class _FakeSettings:
        workflow_timeout_seconds = 1.0
        qa_max_fix_cycles = 3
        run_lease_seconds = 60.0

    monkeypatch.setattr(orchestrator, "resolve_settings", lambda: _FakeSettings())
    s = db_module.new_session()
    try:
        row = s.get(Workflow, wf["id"])
        row.status = "implementing"
        row.run_started_at = time.time() - 10
        row.run_lease_until = time.time() + 60
        for task in row.tasks:
            if task.owner_agent == "fullstack":
                task.status = "in_progress"
                break
        s.commit()
        orchestrator._finish_control(s, row, "timeout_test")
    finally:
        s.close()

    cur = client.get(f"/api/workflows/{wf['id']}").json()
    assert cur["status"] == "failed"
    assert "batas waktu" in (cur["error_message"] or "").lower()
    assert cur["run_active"] is False
    assert all(t["status"] != "in_progress" for t in cur["tasks"])
