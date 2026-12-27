"""Workflow orchestration: state machine + LangGraph execution graphs (PRD §13, §16)."""
from __future__ import annotations

import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from . import db as db_module
from .agents import (
    TaskInterrupted,
    latest_qa_bugs,
    persist_plan,
    run_fullstack_task,
    run_pm_plan,
    run_qa,
)
from .config import resolve_settings
from .events import emit_sync
from .models import Approval, Project, QAReport, Task, Workflow, WorkflowRun, utcnow
from .providers import ProviderManager

# ---------------------------------------------------------------- transitions
VALID_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"validating", "cancelled"},
    "validating": {"planning", "failed", "cancelled"},
    "planning": {"awaiting_approval", "failed", "cancelled"},
    "awaiting_approval": {"planning", "scheduled", "cancelled"},
    "scheduled": {"implementing", "paused", "cancelled", "failed"},
    "implementing": {"implementation_review", "paused", "failed", "cancelled"},
    "implementation_review": {"testing", "blocked", "paused", "cancelled", "failed"},
    "testing": {"fixing", "completed", "blocked", "paused", "cancelled", "failed"},
    "fixing": {"testing", "blocked", "paused", "cancelled", "failed"},
    "paused": {"scheduled", "implementing", "cancelled"},
    "blocked": {"scheduled", "cancelled", "failed"},
    "failed": {"scheduled", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


class TransitionError(Exception):
    pass


def transition(db: Session, wf: Workflow, new_status: str, *, node: str | None = None) -> None:
    if new_status not in VALID_TRANSITIONS.get(wf.status, set()):
        raise TransitionError(f"Transisi tidak valid: {wf.status} -> {new_status}")
    old = wf.status
    wf.status = new_status
    if node is not None:
        wf.current_node = node
    db.commit()
    emit_sync(
        db, "workflow.status_changed",
        {"old_status": old, "status": new_status},
        workflow_id=wf.id,
    )


def recalc_progress(db: Session, wf: Workflow) -> int:
    tasks = list(wf.tasks)
    if not tasks:
        wf.progress = 0
    else:
        # Only genuinely completed tasks count; failed/blocked tasks must not look done.
        done = sum(1 for t in tasks if t.status == "done")
        wf.progress = int(round(done / len(tasks) * 100))
    db.commit()
    return wf.progress


# ------------------------------------------------------- cooperative control
_ACTIVE_PLAN_STATUSES = frozenset({"draft", "validating", "planning"})
_ACTIVE_EXEC_STATUSES = frozenset({
    "scheduled", "implementing", "implementation_review", "testing", "fixing",
})
_ALL_ACTIVE_STATUSES = _ACTIVE_PLAN_STATUSES | _ACTIVE_EXEC_STATUSES


def _deadline_exceeded(started_at: float | None, timeout: float | None = None) -> bool:
    limit = resolve_settings().workflow_timeout_seconds if timeout is None else timeout
    return bool(started_at and limit and limit > 0 and (time.time() - started_at) > limit)


def _stop_requested(_db: Session, workflow_id: str) -> bool:
    """Read control flags through a fresh short session so long nodes see API updates."""
    probe = db_module.new_session()
    try:
        row = probe.execute(
            select(Workflow.status, Workflow.control_action, Workflow.run_started_at)
            .where(Workflow.id == workflow_id)
        ).first()
    finally:
        probe.close()
    if row is None:
        return True
    status, action, started = row
    if action in ("pause", "cancel") or status in ("paused", "cancelled"):
        return True
    return _deadline_exceeded(started)


def _touch_run(run_id: str | None) -> None:
    """Extend the active worker lease while a node/task is making progress."""
    if not run_id:
        return
    s = db_module.new_session()
    try:
        now = time.time()
        lease_until = now + resolve_settings().run_lease_seconds
        s.execute(
            update(Workflow)
            .where(Workflow.run_id == run_id, Workflow.run_lease_until.is_not(None))
            .values(run_heartbeat_at=now, run_lease_until=lease_until)
        )
        s.execute(
            update(WorkflowRun)
            .where(WorkflowRun.id == run_id, WorkflowRun.status == "running")
            .values(heartbeat_at=now, lease_until=lease_until)
        )
        s.commit()
    finally:
        s.close()


def _claim_run(workflow_id: str, kind: str, thread_id: str) -> str | None:
    """Atomically claim a workflow run lease; returns None when another worker owns it."""
    now = time.time()
    allowed = _ACTIVE_PLAN_STATUSES if kind == "plan" else _ACTIVE_EXEC_STATUSES
    run_id = f"RUN-{uuid.uuid4().hex[:12].upper()}"
    owner = f"{os.getpid()}:{threading.get_ident()}"
    s = db_module.new_session()
    try:
        lease_until = now + resolve_settings().run_lease_seconds
        res = s.execute(
            update(Workflow)
            .where(
                Workflow.id == workflow_id,
                Workflow.status.in_(allowed),
                or_(Workflow.run_lease_until.is_(None), Workflow.run_lease_until < now),
            )
            .values(
                run_id=run_id,
                run_owner=owner,
                run_thread_id=thread_id,
                run_started_at=now,
                run_heartbeat_at=now,
                run_lease_until=lease_until,
            )
        )
        if res.rowcount != 1:
            s.rollback()
            return None
        s.add(WorkflowRun(
            id=run_id, workflow_id=workflow_id, kind=kind, status="running",
            thread_id=thread_id, owner=owner, started_at=now,
            heartbeat_at=now, lease_until=lease_until,
        ))
        s.commit()
        return run_id
    finally:
        s.close()


def _release_run(workflow_id: str, run_id: str) -> None:
    s = db_module.new_session()
    try:
        now = time.time()
        wf = s.get(Workflow, workflow_id)
        run = s.get(WorkflowRun, run_id)
        if run is not None and run.status == "running":
            status = wf.status if wf is not None else "finished"
            if run.kind == "plan" and status == "awaiting_approval":
                status = "completed"
            elif status in _ALL_ACTIVE_STATUSES:
                status = "stopped"
            run.status = status
            run.finished_at = now
            run.lease_until = None
            if status == "failed" and wf is not None:
                run.error = wf.error_message
        s.execute(
            update(Workflow)
            .where(Workflow.id == workflow_id, Workflow.run_id == run_id)
            .values(run_lease_until=None, run_owner=None, run_heartbeat_at=None)
        )
        s.commit()
    finally:
        s.close()


def _clear_control_fields(wf: Workflow) -> None:
    wf.control_action = None
    wf.control_requested_at = None


def _clear_run_lease(wf: Workflow) -> None:
    wf.run_lease_until = None
    wf.run_owner = None
    wf.run_heartbeat_at = None


def _close_pending_approvals(wf: Workflow) -> None:
    for approval in wf.approvals:
        if approval.status == "pending":
            approval.status = "rejected"
            approval.decided_at = approval.decided_at or utcnow()
            approval.note = approval.note or "Workflow dibatalkan"


def _lease_active(wf: Workflow) -> bool:
    return bool(wf.run_lease_until and wf.run_lease_until > time.time())


def _apply_stop(
    db: Session,
    wf: Workflow,
    target: str,
    node: str,
    *,
    message: str | None = None,
) -> None:
    if target == "cancelled":
        _close_pending_approvals(wf)
    if target in ("paused", "cancelled", "failed"):
        for task in list(wf.tasks):
            if task.status == "in_progress":
                task.status = "todo"
    _clear_control_fields(wf)
    _clear_run_lease(wf)
    if target == "failed":
        wf.error_message = message or wf.error_message or "Workflow melewati batas waktu eksekusi."
    if wf.status != target:
        transition(db, wf, target, node=node)
    else:
        db.commit()


def _finish_control(db: Session, wf: Workflow, node: str = "stopped") -> None:
    """Apply the persisted control action using fresh DB state after a node stops."""
    s = db_module.new_session()
    try:
        target = s.get(Workflow, wf.id)
        if target is None:
            return
        if target.status in ("paused", "cancelled", "completed"):
            _clear_control_fields(target)
            _clear_run_lease(target)
            s.commit()
            return
        action = target.control_action
        if action == "cancel" and target.status not in ("completed", "paused", "cancelled"):
            _apply_stop(s, target, "cancelled", node)
        elif action == "pause" and target.status in _ACTIVE_EXEC_STATUSES:
            _apply_stop(s, target, "paused", node)
        elif _deadline_exceeded(target.run_started_at) and target.status in _ALL_ACTIVE_STATUSES:
            _apply_stop(
                s, target, "failed", node,
                message="Workflow melewati batas waktu eksekusi dan dihentikan.",
            )
        elif action and target.status not in _ALL_ACTIVE_STATUSES:
            _clear_control_fields(target)
            _clear_run_lease(target)
            s.commit()
    finally:
        s.close()


def _apply_pending_control(workflow_id: str) -> None:
    """Close the tiny race where control arrives just as a graph returns."""
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, workflow_id)
        if wf is None:
            return
        if wf.control_action or (
            wf.status in _ALL_ACTIVE_STATUSES and _deadline_exceeded(wf.run_started_at)
        ):
            _finish_control(s, wf)
    finally:
        s.close()


def _aborted_result(db: Session, wf: Workflow, **extra: Any) -> dict[str, Any]:
    _finish_control(db, wf)
    out: dict[str, Any] = {"workflow_id": wf.id, "aborted": True}
    out.update(extra)
    return out


def _plan_aborted(db: Session, wf: Workflow, error: str = "dibatalkan") -> dict[str, Any]:
    _finish_control(db, wf)
    return {"workflow_id": wf.id, "ok": False, "error": error}


def request_control(db: Session, wf: Workflow, action: str) -> Workflow:
    """Persist pause/cancel; apply immediately when no worker owns an active lease."""
    if action == "cancel":
        if wf.status in ("completed", "cancelled"):
            raise TransitionError(f"Workflow tidak dapat dibatalkan dari status: {wf.status}")
        if _lease_active(wf) and wf.status in _ALL_ACTIVE_STATUSES:
            if wf.control_action != "cancel":
                wf.control_action = "cancel"
                wf.control_requested_at = utcnow()
                db.commit()
                emit_sync(db, "workflow.control_requested", {"action": "cancel"}, workflow_id=wf.id)
            return wf
        _apply_stop(db, wf, "cancelled", "cancelled")
        return wf
    if action == "pause":
        if wf.status == "paused":
            return wf
        if wf.status in _ACTIVE_EXEC_STATUSES:
            if _lease_active(wf):
                if wf.control_action != "pause":
                    wf.control_action = "pause"
                    wf.control_requested_at = utcnow()
                    db.commit()
                    emit_sync(db, "workflow.control_requested", {"action": "pause"}, workflow_id=wf.id)
                return wf
            _apply_stop(db, wf, "paused", "paused")
            return wf
        raise TransitionError(f"Workflow tidak dapat di-pause dari status: {wf.status}")
    raise TransitionError(f"Aksi kontrol tidak dikenal: {action}")


def clear_control(workflow_id: str) -> None:
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, workflow_id)
        if wf is not None:
            _clear_control_fields(wf)
            s.commit()
    finally:
        s.close()


# ------------------------------------------------------- persistent checkpoints
_checkpointer_lock = threading.RLock()
_checkpointer = None
_checkpointer_path: str | None = None
_compiled_graphs: dict[str, object] | None = None


def _reset_graph_cache() -> None:
    global _compiled_graphs
    _compiled_graphs = None


def get_checkpointer() -> SqliteSaver:
    """Persistent SQLite checkpointer (LangGraph) stored in the DOVIA data dir."""
    global _checkpointer, _checkpointer_path
    import sqlite3

    target = str(resolve_settings().data_dir / "checkpoints.sqlite")
    with _checkpointer_lock:
        if _checkpointer is None or _checkpointer_path != target:
            if _checkpointer is not None:
                try:
                    _checkpointer.conn.close()
                except Exception:
                    pass
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(target, check_same_thread=False)
            _checkpointer = SqliteSaver(conn)
            _checkpointer.setup()
            _checkpointer_path = target
            _reset_graph_cache()
        return _checkpointer


def close_checkpointer() -> None:
    global _checkpointer, _checkpointer_path
    with _checkpointer_lock:
        if _checkpointer is not None:
            try:
                _checkpointer.conn.close()
            except Exception:
                pass
        _checkpointer = None
        _checkpointer_path = None
        _reset_graph_cache()


def _thread_config(
    kind: str,
    workflow_id: str,
    recursion_limit: int = 25,
    *,
    thread_id: str | None = None,
) -> dict[str, Any]:
    return {
        "configurable": {"thread_id": thread_id or f"{kind}:{workflow_id}"},
        "recursion_limit": recursion_limit,
    }


def _stored_thread_id(kind: str, workflow_id: str) -> str | None:
    s = db_module.new_session()
    try:
        stored = s.scalar(select(Workflow.run_thread_id).where(Workflow.id == workflow_id))
    finally:
        s.close()
    if stored and stored.startswith(f"{kind}:{workflow_id}"):
        return stored
    return None


def cleanup_checkpoints(kind: str, workflow_id: str, *, keep_thread_id: str | None = None) -> None:
    """Delete old graph checkpoint threads for a workflow (call before a fresh run)."""
    saver = get_checkpointer()
    base = f"{kind}:{workflow_id}"
    with _checkpointer_lock:
        try:
            rows = saver.conn.execute(
                "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id = ? OR thread_id LIKE ?",
                (base, f"{base}:%"),
            ).fetchall()
            for (tid,) in rows:
                if keep_thread_id and tid == keep_thread_id:
                    continue
                saver.delete_thread(tid)
        except Exception:
            pass


def list_checkpoints(
    kind: str,
    workflow_id: str,
    limit: int = 50,
    *,
    thread_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return persisted checkpoints for a workflow graph, newest first."""
    saver = get_checkpointer()
    tid = thread_id or _stored_thread_id(kind, workflow_id) or f"{kind}:{workflow_id}"
    out: list[dict[str, Any]] = []
    with _checkpointer_lock:
        try:
            for item in saver.list(_thread_config(kind, workflow_id, thread_id=tid)):
                step = item.metadata.get("step") if item.metadata else None
                source = item.metadata.get("source") if item.metadata else None
                writes = item.metadata.get("writes") if item.metadata else None
                out.append({
                    "checkpoint_id": item.config["configurable"].get("checkpoint_id") if item.config else None,
                    "thread_id": tid,
                    "step": step,
                    "source": source,
                    "writes": list(writes.keys()) if isinstance(writes, dict) else None,
                    "values": {k: v for k, v in (item.checkpoint.get("channel_values", {}) or {}).items()
                               if k in ("workflow_id", "verdict", "blocked", "iteration", "ok", "error")},
                })
                if len(out) >= limit:
                    break
        except Exception:
            pass
    return out


def _graphs() -> dict[str, object]:
    global _compiled_graphs
    with _checkpointer_lock:
        if _compiled_graphs is None:
            cp = get_checkpointer()
            _compiled_graphs = {"plan": _plan_graph(cp), "exec": _exec_graph(cp)}
        return _compiled_graphs


# ------------------------------------------------------------ plan (PM) graph
class _PlanState(TypedDict, total=False):
    workflow_id: str
    run_id: str
    ok: bool
    error: str


def _node_validate(state: _PlanState) -> _PlanState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"ok": False, "error": "workflow tidak ditemukan"}
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        try:
            if wf.status != "planning":
                transition(s, wf, "validating", node="validate")
        except TransitionError as exc:
            return {"ok": False, "error": str(exc)}
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        project = s.get(Project, wf.project_id)
        if project is None:
            transition(s, wf, "failed", node="validate")
            wf.error_message = "Project tidak ditemukan."
            s.commit()
            return {"ok": False, "error": "project tidak ditemukan"}
        emit_sync(s, "workflow.progress", {"progress": 0}, workflow_id=wf.id)
        return {"workflow_id": wf.id, "ok": True}
    finally:
        s.close()


def _node_plan(state: _PlanState) -> _PlanState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        project = s.get(Project, wf.project_id)
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        if wf.status != "planning":
            transition(s, wf, "planning", node="pm_plan")
        emit_sync(s, "agent.status_changed", {"status": "planning"}, workflow_id=wf.id, agent_role="pm")
        emit_sync(s, "agent.activity", {"activity": "Menyusun rencana implementasi"}, workflow_id=wf.id, agent_role="pm")
        mgr = ProviderManager()
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        try:
            plan = run_pm_plan(s, mgr, wf, project)
        except Exception as exc:
            if _stop_requested(s, wf.id):
                return _plan_aborted(s, wf)
            transition(s, wf, "failed", node="pm_plan")
            wf.error_message = f"PM gagal: {exc}"
            s.commit()
            emit_sync(s, "workflow.error", {"code": "pm_error", "safe_message": "PM gagal menyusun rencana"}, workflow_id=wf.id)
            return {"workflow_id": wf.id, "ok": False, "error": str(exc)}
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        persist_plan(s, wf, plan)
        if _stop_requested(s, wf.id):
            return _plan_aborted(s, wf)
        transition(s, wf, "awaiting_approval", node="approval_gate")
        approval = Approval(workflow_id=wf.id, action_type="plan_review", status="pending")
        s.add(approval)
        s.commit()
        emit_sync(s, "approval.required",
                  {"approval_id": approval.id, "action": "plan_review"},
                  workflow_id=wf.id)
        emit_sync(s, "agent.status_changed", {"status": "waiting_approval"}, workflow_id=wf.id, agent_role="pm")
        return {"workflow_id": wf.id, "ok": True}
    finally:
        s.close()


def _plan_graph(checkpointer=None):
    g = StateGraph(_PlanState)
    g.add_node("validate", _node_validate)
    g.add_node("plan", _node_plan)
    g.set_entry_point("validate")
    g.add_conditional_edges("validate", lambda st: "plan" if st.get("ok") else END, {"plan": "plan", END: END})
    g.add_edge("plan", END)
    return g.compile(checkpointer=checkpointer)


def _mark_workflow_error(workflow_id: str, exc: Exception) -> None:
    """Never leave a workflow silently stuck when the graph worker crashes."""
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, workflow_id)
        if wf is None:
            return
        message = f"{type(exc).__name__}: {exc}"[:500]
        action = wf.control_action
        old = wf.status
        if old not in ("completed", "cancelled", "paused", "failed", "blocked", "awaiting_approval"):
            if action == "cancel":
                _apply_stop(s, wf, "cancelled", "error_control")
            elif action == "pause" and old in _ACTIVE_EXEC_STATUSES:
                _apply_stop(s, wf, "paused", "error_control")
            elif _deadline_exceeded(wf.run_started_at):
                _apply_stop(
                    s, wf, "failed", "error_timeout",
                    message="Workflow melewati batas waktu eksekusi dan dihentikan.",
                )
            else:
                wf.status = "failed"
                wf.current_node = "error"
                wf.error_message = f"Workflow berhenti karena error: {message}"
                _clear_control_fields(wf)
                _clear_run_lease(wf)
                s.commit()
                emit_sync(s, "workflow.status_changed", {"old_status": old, "status": "failed"}, workflow_id=wf.id)
        emit_sync(s, "workflow.error", {"code": "worker_error", "safe_message": message}, workflow_id=wf.id)
    except Exception:
        pass
    finally:
        s.close()


def start_planning(workflow_id: str) -> None:
    """Run validate → PM planning → awaiting_approval (ends at approval gate)."""
    thread_id = f"plan:{workflow_id}"
    run_id = _claim_run(workflow_id, "plan", thread_id)
    if not run_id:
        return
    cleanup_checkpoints("plan", workflow_id)
    graph = _graphs()["plan"]
    try:
        graph.invoke(
            {"workflow_id": workflow_id, "run_id": run_id},
            _thread_config("plan", workflow_id, 10, thread_id=thread_id),
        )
        _apply_pending_control(workflow_id)
    except Exception as exc:
        _mark_workflow_error(workflow_id, exc)
    finally:
        _release_run(workflow_id, run_id)


# -------------------------------------------------------- execution graph
class _ExecState(TypedDict, total=False):
    workflow_id: str
    run_id: str
    iteration: int
    verdict: str
    blocked: bool
    aborted: bool
    error: str
    block_reason: str


def _bug_signature(bugs: list[dict[str, Any]]) -> tuple[tuple[str, str], ...]:
    keys: set[tuple[str, str]] = set()
    for bug in bugs:
        if not isinstance(bug, dict):
            continue
        title = " ".join(str(bug.get("title", "")).strip().lower().split())
        actual = " ".join(str(bug.get("actual", "")).strip().lower().split())[:200]
        if title or actual:
            keys.add((title, actual))
    return tuple(sorted(keys))


def _node_implement(state: _ExecState) -> _ExecState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"aborted": True}
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, blocked=True)
        project = s.get(Project, wf.project_id)
        if wf.status == "scheduled":
            transition(s, wf, "implementing", node="fullstack")
        elif wf.status == "blocked":
            transition(s, wf, "scheduled", node="fullstack")
            transition(s, wf, "implementing", node="fullstack")
        emit_sync(s, "agent.status_changed", {"status": "coding"}, workflow_id=wf.id, agent_role="fullstack")
        mgr = ProviderManager()

        # Process all todo tasks whose dependencies are done
        progressed = True
        while progressed:
            if _stop_requested(s, wf.id):
                return _aborted_result(s, wf, blocked=True)
            progressed = False
            for task in sorted(wf.tasks, key=lambda t: t.order):
                if task.status != "todo" or task.owner_agent == "qa":
                    continue
                deps_ok = all(
                    (s.get(Task, dep_id) is not None and s.get(Task, dep_id).status == "done")
                    for dep_id in task.dependencies
                )
                if not deps_ok:
                    continue
                task.status = "in_progress"
                s.commit()
                emit_sync(s, "task.status_changed", {"status": "in_progress", "title": task.title}, workflow_id=wf.id, task_id=task.id)
                emit_sync(s, "agent.activity",
                          {"activity": f"Mengerjakan: {task.title}", "task_id": task.id},
                          workflow_id=wf.id, task_id=task.id, agent_role="fullstack")
                try:
                    report = run_fullstack_task(
                        s, mgr, wf, project, task,
                        should_stop=lambda: _stop_requested(s, wf.id),
                    )
                except TaskInterrupted:
                    task.status = "todo"
                    s.commit()
                    return _aborted_result(s, wf, blocked=True)
                except Exception as exc:
                    if _stop_requested(s, wf.id):
                        task.status = "todo"
                        s.commit()
                        return _aborted_result(s, wf, blocked=True)
                    task.status = "failed"
                    s.commit()
                    emit_sync(s, "workflow.error", {"code": "fullstack_error", "safe_message": str(exc)[:200]}, workflow_id=wf.id, task_id=task.id)
                    return {"workflow_id": wf.id, "blocked": True, "error": str(exc)}
                task.status = "done"
                s.commit()
                recalc_progress(s, wf)
                emit_sync(s, "task.status_changed", {"status": "done", "title": task.title}, workflow_id=wf.id, task_id=task.id)
                emit_sync(s, "workflow.progress", {"progress": wf.progress, "source": "task_count"}, workflow_id=wf.id)
                emit_sync(s, "agent.activity",
                          {"activity": report.summary, "changed_files": [c.path for c in report.changed_files]},
                          workflow_id=wf.id, task_id=task.id, agent_role="fullstack")
                progressed = True
                if _stop_requested(s, wf.id):
                    return _aborted_result(s, wf, blocked=True)
                break  # re-evaluate dependencies from the start
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, blocked=True)
        transition(s, wf, "implementation_review", node="handoff")
        transition(s, wf, "testing", node="qa")
        return {"workflow_id": wf.id, "iteration": state.get("iteration", 0), "blocked": False}
    finally:
        s.close()


def _node_qa(state: _ExecState) -> _ExecState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"aborted": True, "verdict": "fail"}
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, verdict="fail")
        project = s.get(Project, wf.project_id)
        for task in wf.tasks:
            if task.owner_agent == "qa" and task.status in ("todo", "failed", "blocked"):
                task.status = "in_progress"
        s.commit()
        prev_report = (
            s.query(QAReport)
            .filter(QAReport.workflow_id == wf.id)
            .order_by(QAReport.created_at.desc(), QAReport.id.desc())
            .first()
        )
        prev_keys = _bug_signature(list(prev_report.bugs or [])) if prev_report else ()
        emit_sync(s, "agent.status_changed", {"status": "testing"}, workflow_id=wf.id, agent_role="qa")
        emit_sync(s, "agent.activity", {"activity": "Menjalankan verifikasi QA"}, workflow_id=wf.id, agent_role="qa")
        mgr = ProviderManager()
        try:
            report = run_qa(s, mgr, wf, project, task=None)
        except Exception as exc:
            if _stop_requested(s, wf.id):
                return _aborted_result(s, wf, verdict="fail")
            wf.error_message = f"QA gagal: {str(exc)[:400]}"
            s.commit()
            emit_sync(s, "workflow.error", {"code": "qa_error", "safe_message": str(exc)[:200]},
                      workflow_id=wf.id, agent_role="qa")
            if wf.status == "testing":
                transition(s, wf, "failed", node="qa_error")
            return {"workflow_id": wf.id, "verdict": "fail", "blocked": True, "aborted": True, "error": str(exc)}
        emit_sync(s, "qa.completed",
                  {"verdict": report.verdict, "summary": report.summary},
                  workflow_id=wf.id, agent_role="qa")
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, verdict="fail")
        if report.verdict == "pass":
            for task in wf.tasks:
                if task.owner_agent == "qa" and task.status != "done":
                    task.status = "done"
            s.commit()
            recalc_progress(s, wf)
            emit_sync(s, "workflow.progress", {"progress": wf.progress, "source": "task_count"}, workflow_id=wf.id)
            return {"workflow_id": wf.id, "verdict": "pass", "blocked": False}
        iteration = int(state.get("iteration", 0))
        max_cycles = resolve_settings().qa_max_fix_cycles
        cur_keys = _bug_signature([b.model_dump() for b in report.bugs])
        no_progress = bool(
            prev_report is not None and prev_report.verdict != "pass" and prev_keys == cur_keys
        )
        if report.verdict == "blocked" or iteration >= max_cycles or no_progress:
            for task in wf.tasks:
                if task.owner_agent == "qa":
                    task.status = "blocked"
            s.commit()
            recalc_progress(s, wf)
            if report.verdict == "blocked":
                reason = "QA melaporkan blocked; butuh keputusan pengguna."
            elif no_progress:
                reason = (
                    f"QA tidak menemukan kemajuan pada iterasi {iteration}: "
                    "temuan bug sama dengan laporan QA sebelumnya."
                )
            else:
                reason = f"Batas siklus perbaikan QA ({max_cycles}) tercapai; butuh keputusan pengguna."
            return {
                "workflow_id": wf.id, "verdict": "fail", "blocked": True,
                "iteration": iteration, "block_reason": reason,
            }
        return {"workflow_id": wf.id, "verdict": "fail", "blocked": False, "iteration": iteration + 1}
    finally:
        s.close()


def _node_fix(state: _ExecState) -> _ExecState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"aborted": True}
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, blocked=True)
        wf.iteration = int(state.get("iteration", wf.iteration))
        s.commit()
        if wf.status != "fixing":
            transition(s, wf, "fixing", node="fullstack_fix")
        emit_sync(s, "agent.status_changed", {"status": "fixing"}, workflow_id=wf.id, agent_role="fullstack")
        project = s.get(Project, wf.project_id)
        mgr = ProviderManager()
        bugs = latest_qa_bugs(s, wf.id)
        emit_sync(s, "handoff.submitted",
                  {"from_agent": "qa", "to_agent": "fullstack", "bug_count": len(bugs),
                   "objective": "Perbaiki bug hasil QA"},
                  workflow_id=wf.id, agent_role="fullstack")
        emit_sync(s, "agent.activity",
                  {"activity": f"Memperbaiki {len(bugs)} bug QA (iterasi {wf.iteration})"},
                  workflow_id=wf.id, agent_role="fullstack")
        # Re-run Fullstack for implementation tasks (skip QA-owned verification tasks)
        for task in sorted(wf.tasks, key=lambda t: t.order):
            if task.owner_agent == "qa":
                continue
            if _stop_requested(s, wf.id):
                return _aborted_result(s, wf, blocked=True)
            task.status = "in_progress"
            s.commit()
            emit_sync(s, "task.status_changed", {"status": "in_progress", "title": task.title}, workflow_id=wf.id, task_id=task.id)
            try:
                report = run_fullstack_task(
                    s, mgr, wf, project, task, is_fix=True,
                    should_stop=lambda: _stop_requested(s, wf.id),
                )
            except TaskInterrupted:
                task.status = "todo"
                s.commit()
                return _aborted_result(s, wf, blocked=True)
            except Exception as exc:
                if _stop_requested(s, wf.id):
                    task.status = "todo"
                    s.commit()
                    return _aborted_result(s, wf, blocked=True)
                task.status = "failed"
                s.commit()
                emit_sync(s, "workflow.error", {"code": "fix_error", "safe_message": str(exc)[:200]}, workflow_id=wf.id, task_id=task.id)
                return {"workflow_id": wf.id, "blocked": True, "error": str(exc)}
            task.status = "done"
            s.commit()
            recalc_progress(s, wf)
            emit_sync(s, "workflow.progress", {"progress": wf.progress, "source": "task_count"}, workflow_id=wf.id)
            emit_sync(s, "agent.activity",
                      {"activity": report.summary, "changed_files": [c.path for c in report.changed_files]},
                      workflow_id=wf.id, task_id=task.id, agent_role="fullstack")
            emit_sync(s, "task.status_changed", {"status": "done", "title": task.title}, workflow_id=wf.id, task_id=task.id)
            if _stop_requested(s, wf.id):
                return _aborted_result(s, wf, blocked=True)
        recalc_progress(s, wf)
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf, blocked=True)
        if wf.status == "fixing":
            transition(s, wf, "testing", node="qa")
        return {"workflow_id": wf.id, "iteration": state.get("iteration", 1)}
    finally:
        s.close()


def _node_finalize(state: _ExecState) -> _ExecState:
    _touch_run(state.get("run_id"))
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"aborted": True}
        if _stop_requested(s, wf.id):
            return _aborted_result(s, wf)
        wf.iteration = int(state.get("iteration", wf.iteration))
        wf.progress = 100
        wf.final_summary = (
            f"Workflow {wf.id} selesai. Semua task selesai dan QA verdict Pass. "
            f"Prompt: {wf.prompt[:200]}"
        )
        s.commit()
        if wf.status == "testing":
            transition(s, wf, "completed", node="finalize")
        emit_sync(s, "agent.status_changed", {"status": "success"}, workflow_id=wf.id, agent_role="qa")
        emit_sync(s, "workflow.completed", {"summary": wf.final_summary}, workflow_id=wf.id)
        return {"workflow_id": wf.id, "verdict": "pass", "blocked": False}
    finally:
        s.close()


def _node_blocked(state: _ExecState) -> _ExecState:
    s = db_module.new_session()
    try:
        wf = s.get(Workflow, state["workflow_id"])
        if wf is None:
            return {"blocked": True, "verdict": "fail"}
        if state.get("aborted"):
            return _aborted_result(s, wf)
        wf.iteration = int(state.get("iteration", wf.iteration))
        block_reason = str(state.get("block_reason") or "").strip()
        if block_reason:
            wf.error_message = block_reason[:400]
        s.commit()
        if wf.status in ("testing", "fixing", "implementation_review", "implementing"):
            if state.get("error"):
                wf.error_message = f"Workflow terhenti: {str(state.get('error'))[:400]}"
                s.commit()
            transition(s, wf, "blocked", node="blocked")
            for task in wf.tasks:
                if task.owner_agent == "qa" and task.status not in ("done",):
                    task.status = "blocked"
            s.commit()
            recalc_progress(s, wf)
        safe_message = block_reason or "QA fix cycle limit tercapai atau QA blocked; butuh keputusan pengguna"
        emit_sync(s, "workflow.error",
                  {"code": "blocked", "safe_message": safe_message},
                  workflow_id=wf.id)
        emit_sync(s, "agent.status_changed", {"status": "error"}, workflow_id=wf.id, agent_role="qa")
        return {"workflow_id": wf.id, "blocked": True, "verdict": "fail"}
    finally:
        s.close()


def _after_implement(state: _ExecState) -> str:
    if state.get("aborted"):
        return END
    if state.get("blocked"):
        return "blocked"
    return "qa"


def _after_qa(state: _ExecState) -> str:
    if state.get("aborted"):
        return END
    if state.get("verdict") == "pass":
        return "finalize"
    if state.get("blocked"):
        return "blocked"
    return "fix"


def _after_fix(state: _ExecState) -> str:
    if state.get("aborted"):
        return END
    if state.get("blocked"):
        return "blocked"
    return "qa"


def _exec_graph(checkpointer=None):
    g = StateGraph(_ExecState)
    g.add_node("implement", _node_implement)
    g.add_node("qa", _node_qa)
    g.add_node("fix", _node_fix)
    g.add_node("finalize", _node_finalize)
    g.add_node("blocked", _node_blocked)
    g.set_entry_point("implement")
    g.add_conditional_edges("implement", _after_implement, {"blocked": "blocked", "qa": "qa", END: END})
    g.add_conditional_edges("qa", _after_qa, {"finalize": "finalize", "fix": "fix", "blocked": "blocked", END: END})
    g.add_conditional_edges("fix", _after_fix, {"blocked": "blocked", "qa": "qa", END: END})
    g.add_edge("finalize", END)
    g.add_edge("blocked", END)
    return g.compile(checkpointer=checkpointer)


def run_execution(workflow_id: str, *, fresh: bool = False) -> None:
    max_cycles = resolve_settings().qa_max_fix_cycles
    key = f"exec:{workflow_id}" + (f":r{uuid.uuid4().hex[:8]}" if fresh else "")
    run_id = _claim_run(workflow_id, "exec", key)
    if not run_id:
        return
    # Fresh resumes start from a new checkpoint thread; remove stale threads so old
    # checkpoints do not accumulate indefinitely.
    cleanup_checkpoints("exec", workflow_id, keep_thread_id=key)
    graph = _graphs()["exec"]
    try:
        graph.invoke(
            {"workflow_id": workflow_id, "iteration": 0, "run_id": run_id},
            {
                "configurable": {"thread_id": key},
                "recursion_limit": max_cycles * 2 + 10,
            },
        )
        _apply_pending_control(workflow_id)
    except Exception as exc:
        _mark_workflow_error(workflow_id, exc)
    finally:
        _release_run(workflow_id, run_id)


# ------------------------------------------------------------ approval actions
def approve_workflow(db: Session, wf: Workflow, note: str = "") -> Approval:
    if wf.status != "awaiting_approval":
        raise TransitionError(f"Workflow tidak sedang menunggu approval (status: {wf.status})")
    approval = (
        db.query(Approval)
        .filter(Approval.workflow_id == wf.id, Approval.status == "pending")
        .order_by(Approval.requested_at.desc())
        .first()
    )
    if approval is None:
        raise TransitionError("Tidak ada approval pending untuk workflow ini")
    approval.status = "approved"
    approval.decided_at = utcnow()
    approval.note = note
    db.commit()
    transition(db, wf, "scheduled", node="approved")
    emit_sync(db, "agent.activity", {"activity": "Rencana disetujui pengguna"}, workflow_id=wf.id, agent_role="pm")
    return approval


def revise_workflow(db: Session, wf: Workflow, note: str = "") -> Approval:
    if wf.status != "awaiting_approval":
        raise TransitionError(f"Workflow tidak sedang menunggu approval (status: {wf.status})")
    approval = (
        db.query(Approval)
        .filter(Approval.workflow_id == wf.id, Approval.status == "pending")
        .order_by(Approval.requested_at.desc())
        .first()
    )
    if approval is None:
        raise TransitionError("Tidak ada approval pending untuk workflow ini")
    approval.status = "revised"
    approval.decided_at = utcnow()
    approval.note = note
    db.commit()
    transition(db, wf, "planning", node="revision")
    return approval


def reject_workflow(db: Session, wf: Workflow, note: str = "") -> Approval:
    if wf.status != "awaiting_approval":
        raise TransitionError(f"Workflow tidak sedang menunggu approval (status: {wf.status})")
    approval = (
        db.query(Approval)
        .filter(Approval.workflow_id == wf.id, Approval.status == "pending")
        .order_by(Approval.requested_at.desc())
        .first()
    )
    if approval is None:
        raise TransitionError("Tidak ada approval pending untuk workflow ini")
    approval.status = "rejected"
    approval.decided_at = utcnow()
    approval.note = note
    db.commit()
    transition(db, wf, "cancelled", node="rejected")
    return approval


def start_planning_in_background(workflow_id: str) -> threading.Thread:
    t = threading.Thread(target=start_planning, args=(workflow_id,), daemon=True)
    t.start()
    return t


def run_execution_in_background(workflow_id: str, *, fresh: bool = False) -> threading.Thread:
    t = threading.Thread(target=run_execution, args=(workflow_id,), kwargs={"fresh": fresh}, daemon=True)
    t.start()
    return t

def recover_interrupted_workflows(db: Session) -> list[dict[str, Any]]:
    """Startup recovery (DOV-115): never leave workflows stuck in transient states.

    - planning/validating interrupted by a crash/restart -> failed (user can create a new request)
    - execution-stage workflows (scheduled/implementing/review/testing/fixing) -> paused,
      so the user can Resume from the UI/API.
    - awaiting_approval and terminal states are untouched.
    Persisted LangGraph checkpoints in checkpoints.sqlite remain available for inspection.
    """
    plan_stage = {"validating", "planning"}
    exec_stage = {"scheduled", "implementing", "implementation_review", "testing", "fixing"}
    now = time.time()
    db.execute(
        update(WorkflowRun)
        .where(WorkflowRun.status == "running")
        .values(status="interrupted", finished_at=now, lease_until=None, error="Terhenti karena restart.")
    )
    db.commit()
    recovered: list[dict[str, Any]] = []
    for wf in db.query(Workflow).filter(Workflow.status.in_(plan_stage | exec_stage)).all():
        old = wf.status
        action = wf.control_action
        _clear_control_fields(wf)
        _clear_run_lease(wf)
        if action == "cancel":
            new = "cancelled"
            _close_pending_approvals(wf)
            wf.error_message = "Dibatalkan sebelum restart."
        elif action == "pause" and old in exec_stage:
            new = "paused"
            wf.error_message = "Terhenti karena restart; klik Resume untuk melanjutkan eksekusi."
        elif old in plan_stage:
            new = "failed"
            wf.error_message = "Terhenti karena restart saat perencanaan; silakan buat permintaan baru."
        else:
            new = "paused"
            wf.error_message = "Terhenti karena restart; klik Resume untuk melanjutkan eksekusi."
        # Reset tasks interrupted mid-flight so a resume actually re-runs them.
        if new in ("paused", "cancelled"):
            for task in wf.tasks:
                if task.status in ("in_progress", "failed", "blocked"):
                    task.status = "todo"
        wf.status = new
        wf.current_node = "recovered_on_startup"
        db.commit()
        emit_sync(db, "workflow.status_changed",
                  {"old_status": old, "status": new, "recovered": True, "control_action": action},
                  workflow_id=wf.id)
        if action == "cancel":
            emit_sync(db, "workflow.control_applied", {"action": "cancel", "recovered": True}, workflow_id=wf.id)
        elif new in ("paused", "failed"):
            emit_sync(db, "workflow.error", {"code": "interrupted_by_restart", "safe_message": wf.error_message}, workflow_id=wf.id)
        recovered.append({"workflow_id": wf.id, "old_status": old, "status": new, "control_action": action})
    return recovered
