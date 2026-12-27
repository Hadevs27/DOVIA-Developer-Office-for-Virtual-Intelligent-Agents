"""Reliability tests: QA fail→fix→pass, persistent checkpoints, migrations, backup/restore, restart recovery."""
import time
from pathlib import Path

import pytest


def test_qa_fail_then_fix_passes(client, workspace):
    failing_then_fixed = (
        "python -c \"import pathlib,sys; "
        "sys.exit(0 if pathlib.Path('dovia_generated/fixed.flag').exists() else 1)\""
    )
    proj = client.post("/api/projects", json={
        "name": "FixLoop", "workspace_path": str(workspace), "allowed_commands": [failing_then_fixed],
    }).json()
    wf = client.post("/api/workflows?sync=true", json={
        "project_id": proj["id"], "prompt": "Perbaiki fitur sampai QA pass",
    }).json()
    assert wf["status"] == "awaiting_approval"
    r = client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": "ok"})
    assert r.status_code == 200
    final = client.get(f"/api/workflows/{wf['id']}").json()
    assert final["status"] == "completed", final.get("error_message")
    verdicts = [q["verdict"] for q in final["qa_reports"]]
    assert verdicts == ["fail", "pass"], verdicts
    assert final["iteration"] == 1
    assert (workspace / "dovia_generated" / "fixed.flag").exists()
    ev_types = [e["type"] for e in client.get(f"/api/workflows/{wf['id']}/events").json()]
    assert "handoff.submitted" in ev_types


def test_persistent_checkpoints(client, workspace):
    proj = client.post("/api/projects", json={"name": "CP", "workspace_path": str(workspace)}).json()
    wf = client.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Checkpoint test"}).json()
    plan_cp = client.get(f"/api/workflows/{wf['id']}/checkpoints?kind=plan").json()
    assert plan_cp["checkpoints"], "expected persisted plan checkpoints"
    steps = {c["step"] for c in plan_cp["checkpoints"]}
    assert {0, 1, 2} <= steps

    client.post(f"/api/workflows/{wf['id']}/approve?sync=true", json={"note": ""})
    exec_cp = client.get(f"/api/workflows/{wf['id']}/checkpoints?kind=exec").json()
    assert exec_cp["checkpoints"]
    exec_steps = {c["step"] for c in exec_cp["checkpoints"]}
    assert max(exec_steps) >= 2
    # Checkpoint DB file lives in the data directory
    assert (Path(client.app.state.settings.data_dir) / "checkpoints.sqlite").exists()


def test_migrations_idempotent_and_stamp(tmp_path, isolated_env):
    from dovia import models  # noqa: F401
    from dovia.db import Base
    from dovia.migration import current_revision, head_revision, run_migrations

    db = tmp_path / "fresh" / "mig.db"
    assert current_revision(db) is None
    rev = run_migrations(db)
    assert rev == head_revision()
    assert run_migrations(db) == rev  # idempotent

    # Legacy database created via create_all (no alembic_version) gets stamped
    legacy = tmp_path / "legacy" / "legacy.db"
    legacy.parent.mkdir(parents=True)
    from sqlalchemy import create_engine

    eng = create_engine(f"sqlite:///{legacy}")
    Base.metadata.create_all(bind=eng)
    eng.dispose()
    assert run_migrations(legacy) == rev
    info = tmp_path / "legacy" / "legacy.db.pre-migrate.bak"
    assert info.exists()


def test_backup_restore_roundtrip(tmp_path, isolated_env, workspace):
    from fastapi.testclient import TestClient

    from dovia import db as db_module
    from dovia.api import create_app
    from dovia.backup import BackupError, backup_database, check_integrity, restore_database
    from dovia.config import get_settings

    settings = get_settings()
    with TestClient(create_app(settings)) as c:
        proj = c.post("/api/projects", json={"name": "BackupMe", "workspace_path": str(workspace)}).json()
        before = len(c.get("/api/projects").json())

    info = backup_database(settings)
    assert Path(info["path"]).exists()
    assert check_integrity(info["path"])["ok"] is True

    # Corrupt / non-DB backup rejected
    bad = tmp_path / "bad.db"
    bad.write_text("not a database")
    with pytest.raises(BackupError):
        restore_database(bad, settings)

    # Mutate DB: remove the project, then restore
    db_module.reset_engine_for_tests()
    from sqlalchemy import create_engine, text

    eng = create_engine(f"sqlite:///{settings.db_path}")
    with eng.begin() as conn:
        conn.execute(text("DELETE FROM projects WHERE id = :pid"), {"pid": proj["id"]})
    eng.dispose()
    # App factory remains usable while DB is mutated externally

    res = restore_database(info["path"], settings)
    assert res["safety_backup"] and Path(res["safety_backup"]).exists()
    db_module.reset_engine_for_tests()
    with TestClient(create_app(settings)) as c2:
        after = len(c2.get("/api/projects").json())
        assert after == before
        assert any(p["id"] == proj["id"] for p in c2.get("/api/projects").json())


def test_restart_recovery_pauses_then_resume_completes(tmp_path, isolated_env, workspace):
    from fastapi.testclient import TestClient

    from dovia import db as db_module
    from dovia.api import create_app
    from dovia.config import get_settings
    from dovia.models import Workflow

    settings = get_settings()
    with TestClient(create_app(settings)) as c:
        proj = c.post("/api/projects", json={"name": "Recover", "workspace_path": str(workspace)}).json()
        wf = c.post("/api/workflows?sync=true", json={"project_id": proj["id"], "prompt": "Recovery test"}).json()
        assert wf["status"] == "awaiting_approval"
        # Simulate crash mid-execution: DB says implementing while no worker runs
        s = db_module.new_session()
        row = s.get(Workflow, wf["id"])
        row.status = "implementing"
        s.commit()
        s.close()

    db_module.reset_engine_for_tests()
    with TestClient(create_app(settings)) as c2:
        status = c2.get(f"/api/workflows/{wf['id']}").json()
        assert status["status"] == "paused"
        assert "restart" in (status["error_message"] or "").lower()
        assert any(r["workflow_id"] == wf["id"] for r in c2.app.state.recovered_workflows)
        # Terminal / awaiting_approval workflows are not touched by recovery
        r = c2.post(f"/api/workflows/{wf['id']}/resume", json={})
        assert r.status_code == 200, r.text
        deadline = time.time() + 10
        final = None
        while time.time() < deadline:
            final = c2.get(f"/api/workflows/{wf['id']}").json()
            if final["status"] in ("completed", "blocked", "failed"):
                break
            time.sleep(0.1)
        assert final["status"] == "completed", final.get("error_message")
