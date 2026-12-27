"""Lightweight performance/resource smoke harness (DOV-116).

Seeds a realistic local dataset (many workflows, tasks, events) in an isolated
data directory and measures read-path latency of the most frequently polled
API endpoints. Run via `python scripts/perf_smoke.py` or the pytest suite.
"""
from __future__ import annotations

import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

from .models import Event, Project, Task, Workflow


def seed_perf_data(db: Any, project_id: str, *, workflows: int = 25, tasks_per: int = 8, events: int = 600) -> list[str]:
    ids: list[str] = []
    for i in range(workflows):
        wf = Workflow(
            project_id=project_id, prompt=f"Performance workload {i}", status="completed",
            progress=100, plan={"project_brief": "perf", "requirements": ["r"], "tasks": [], "risks": []},
            final_summary="selesai",
        )
        db.add(wf)
        db.flush()
        ids.append(wf.id)
        for t in range(tasks_per):
            db.add(Task(
                workflow_id=wf.id, title=f"Task {t} workflow {i}", description="x" * 80,
                owner_agent="fullstack" if t < tasks_per - 2 else "qa",
                status="done", priority="medium", order=t,
                acceptance_criteria=["kriteria"] * 3,
            ))
    for e in range(events):
        db.add(Event(
            workflow_id=ids[e % len(ids)], event_type="agent.activity",
            payload={"activity": f"event {e}", "agent_role": "fullstack"},
        ))
    db.commit()
    return ids


def _time_calls(fn, runs: int = 7) -> dict[str, float]:
    samples_ms: list[float] = []
    for _ in range(runs):
        t0 = time.perf_counter()
        result = fn()
        samples_ms.append((time.perf_counter() - t0) * 1000)
        if hasattr(result, "status_code") and result.status_code != 200:
            raise RuntimeError(f"perf call failed: HTTP {result.status_code}")
    samples_ms.sort()
    return {
        "median_ms": round(statistics.median(samples_ms), 2),
        "p95_ms": round(samples_ms[max(0, int(len(samples_ms) * 0.95) - 1)], 2),
        "max_ms": round(max(samples_ms), 2),
    }


def run_perf_smoke(*, workflows: int = 25, tasks_per: int = 8, events: int = 600) -> dict[str, Any]:
    from fastapi.testclient import TestClient

    from . import db as db_module
    from .api import create_app
    from .config import Settings

    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="dovia-perf-") as tmp:
        settings = Settings(data_dir=Path(tmp))
        db_module.reset_engine_for_tests()
        app = create_app(settings)
        with TestClient(app) as client:
            db = db_module.new_session()
            try:
                project = db.query(Project).first()
                assert project is not None
                project_id = project.id
                seed_perf_data(db, project_id, workflows=workflows, tasks_per=tasks_per, events=events)
                client.get("/api/projects")
                wf_ids = [w.id for w in db.query(Workflow).all()]
                detail_id = wf_ids[0]
                results["dataset"] = {"workflows": workflows, "tasks": workflows * tasks_per, "events": events}
                results["endpoints"] = {
                    "GET /api/workflows": _time_calls(lambda: client.get("/api/workflows")),
                    "GET /api/workflows/{id}": _time_calls(lambda: client.get(f"/api/workflows/{detail_id}")),
                    "GET /api/events?limit=100": _time_calls(lambda: client.get("/api/events?limit=100")),
                    "GET /api/status": _time_calls(lambda: client.get("/api/status")),
                    "GET /api/agents": _time_calls(lambda: client.get("/api/agents")),
                    "GET /api/projects": _time_calls(lambda: client.get("/api/projects")),
                }
                db.close()
            finally:
                db_module.reset_engine_for_tests()
    return results
