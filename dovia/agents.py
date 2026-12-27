"""The three DOVIA agents: PM, Fullstack, QA (PRD §10).

Agents only ever talk to the LLM Provider Manager and the Workspace tools.
Each agent validates its structured output with Pydantic before persisting.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from sqlalchemy.orm import Session

from .models import (
    AgentConfig,
    Artifact,
    Execution,
    Project,
    QAReport,
    Task,
    Workflow,
    utcnow,
)
from .providers import LLMRequest, ProviderError, ProviderManager
from .schemas import (
    BugReport,
    ImplementationReport,
    PMPlan,
    QAReportSchema,
    TestResult,
)
from .workspace import (
    CommandRunner,
    WorkspaceError,
    WorkspaceGuard,
    WorkspaceTransaction,
    split_command,
)

PM_JSON_SCHEMA = """{"project_brief": str, "requirements": [str], "tasks": [{"title": str, "description": str,
 "owner_agent": "fullstack"|"qa", "priority": "high"|"medium"|"low",
 "dependencies": [task titles], "acceptance_criteria": [str]}], "risks": [str]}"""
FULLSTACK_JSON_SCHEMA = """{"summary": str,
 "files": [{"path": relative_path, "content": full_text}],
 "edits": [{"path": relative_path, "old": exact_old_text, "new": replacement_text, "replace_all": false}],
 "known_limitations": [str]}"""
QA_JSON_SCHEMA = '{"verdict": "pass"|"fail"|"blocked", "summary": str, "test_results": [...], "bugs": [...], "recommendation": str}'

# Output contracts are always appended for custom system prompts so a user-supplied
# persona prompt can never remove the required JSON structure.
OUTPUT_CONTRACTS = {
    "pm": "Return ONLY a JSON object matching:\n" + PM_JSON_SCHEMA,
    "fullstack": "Return ONLY a JSON object matching:\n" + FULLSTACK_JSON_SCHEMA,
    "qa": "Return ONLY a JSON object matching:\n" + QA_JSON_SCHEMA,
}

PM_SYSTEM_PROMPT = """You are PM Agent of DOVIA, a software project manager.
You NEVER write source code and NEVER run commands.
""" + OUTPUT_CONTRACTS["pm"] + """
Create small, verifiable tasks. Dependencies must reference earlier task titles."""

FULLSTACK_SYSTEM_PROMPT = """You are Fullstack Agent of DOVIA. You implement approved tasks inside the
project workspace only. """ + OUTPUT_CONTRACTS["fullstack"] + """
Rules:
- Prefer small `edits` for existing files; `old` must exactly match current file text and be unique.
- Use `files` for new files or when rewriting a whole file. Do not use both for the same file in one reply.
- Only relative paths; never touch secrets (.env, keys, credentials) or escape the workspace.
- Preserve existing project conventions, tests, and user changes; keep changes minimal and verifiable.
- If existing contents given in context are truncated, make edits target only text you can see."""

QA_SYSTEM_PROMPT = """You are QA Agent of DOVIA. You never modify source code.
You verify implementation against acceptance criteria using command results and file evidence.
""" + OUTPUT_CONTRACTS["qa"]


def _agent_cfg(db: Session, role: str) -> AgentConfig:
    cfg = db.query(AgentConfig).filter(AgentConfig.role == role).first()
    if cfg is None:
        raise ProviderError("config_error", f"Agent config tidak ditemukan untuk role {role}")
    if not cfg.enabled:
        raise ProviderError("config_error", f"Agent {role} dinonaktifkan")
    return cfg


def _agent_prompt(cfg: AgentConfig, default: str, role: str = "") -> str:
    custom = cfg.prompt.strip() if cfg.prompt and cfg.prompt.strip() else ""
    if not custom:
        return default
    contract = OUTPUT_CONTRACTS.get(role, "")
    if contract and contract not in custom:
        custom = custom + "\n\n" + contract
    return custom


def default_prompt_for(role: str, cfg: AgentConfig | None = None) -> str:
    """Return the effective system prompt for a role (used by the UI to show defaults)."""
    defaults = {"pm": PM_SYSTEM_PROMPT, "fullstack": FULLSTACK_SYSTEM_PROMPT, "qa": QA_SYSTEM_PROMPT}
    base = defaults.get(role, "")
    if cfg is None:
        return base
    return _agent_prompt(cfg, base, role)


def _extract_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from model text, tolerating code fences."""
    import json

    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start >= 0 and end > start:
        data = json.loads(cleaned[start : end + 1])
        if isinstance(data, dict):
            return data
    raise ValueError("Output agent bukan JSON object valid")


class TaskInterrupted(Exception):
    """Raised when a running workflow asks the current task to stop (pause/cancel/timeout)."""


def _dedupe_bugs(bugs: list[BugReport]) -> list[BugReport]:
    seen: set[tuple[str, str]] = set()
    out: list[BugReport] = []
    for bug in bugs:
        title = " ".join((bug.title or "").strip().lower().split())
        actual = " ".join((bug.actual or "").strip().lower().split())[:200]
        key = (title, actual)
        if key in seen:
            continue
        seen.add(key)
        out.append(bug)
    return out


def _dedupe_test_results(results: list[TestResult]) -> list[TestResult]:
    seen: set[tuple[str, str, str]] = set()
    out: list[TestResult] = []
    for result in results:
        key = (result.name.strip().lower(), result.outcome, (result.detail or "")[:120])
        if key in seen:
            continue
        seen.add(key)
        out.append(result)
    return out


def _trim_command_results(results: list[dict[str, Any]], limit: int = 1500) -> list[dict[str, Any]]:
    """Keep QA prompts bounded even when a command emits a lot of output."""
    trimmed: list[dict[str, Any]] = []
    for item in results:
        copy = dict(item)
        for field in ("stdout", "stderr"):
            value = copy.get(field)
            if isinstance(value, str) and len(value) > limit:
                copy[field] = value[-limit:]
        trimmed.append(copy)
    return trimmed


class WorkspaceScope:
    """Builds a WorkspaceGuard + CommandRunner from a project."""

    def __init__(self, project: Project) -> None:
        from .config import resolve_settings

        self.guard = WorkspaceGuard(project.workspace_path)
        cmds = list(project.policy.allowed_commands) if project.policy else []
        self.runner = CommandRunner(self.guard, cmds, sandbox_mode=resolve_settings().sandbox_mode)


def _normalize_fullstack(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw) if isinstance(raw, dict) else {}
    if not isinstance(data.get("summary"), str) or not data["summary"].strip():
        data["summary"] = "Implementasi selesai"
    for key in ("files", "edits", "known_limitations"):
        if not isinstance(data.get(key), list):
            data[key] = []
    return data


def _normalize_qa_report(raw: dict[str, Any]) -> dict[str, Any]:
    """Map common LLM QA output variants onto QAReportSchema before validation."""
    if not isinstance(raw, dict):
        raw = {}

    def _verdict(value: Any) -> str:
        text = str(value or "").strip().lower()
        return text if text in ("pass", "fail", "blocked") else "fail"

    outcomes = {
        "pass": "pass", "passed": "pass", "ok": "pass", "success": "pass",
        "fail": "fail", "failed": "fail", "error": "error", "blocked": "fail",
        "skipped": "skipped",
    }
    test_results: list[dict[str, Any]] = []
    raw_results = raw.get("test_results") or raw.get("tests") or raw.get("results") or []
    if isinstance(raw_results, list):
        for item in raw_results:
            if isinstance(item, dict):
                name = item.get("name") or item.get("task") or item.get("title") or item.get("test") or "test"
                status = str(item.get("outcome") or item.get("status") or item.get("result") or "").lower()
                command = item.get("command")
                detail = item.get("detail") or item.get("details") or item.get("message") or ""
                test_results.append({
                    "name": str(name)[:200],
                    "command": str(command)[:300] if command else None,
                    "outcome": outcomes.get(status, "pass"),
                    "detail": str(detail)[:1000],
                })
            elif isinstance(item, str):
                test_results.append({"name": item[:200], "command": None, "outcome": "pass", "detail": ""})

    bugs: list[dict[str, Any]] = []
    raw_bugs = raw.get("bugs") or raw.get("issues") or []
    if isinstance(raw_bugs, list):
        for item in raw_bugs:
            if isinstance(item, dict):
                severity = str(item.get("severity") or "medium").lower()
                if severity not in ("critical", "high", "medium", "low"):
                    severity = "high" if severity in ("blocked", "error", "critical") else "medium"
                steps = item.get("reproduction_steps") or item.get("steps") or []
                if isinstance(steps, str):
                    steps = [steps]
                title = item.get("title") or item.get("issue") or item.get("component") or item.get("summary") or "Bug"
                actual = item.get("actual") or item.get("details") or item.get("description") or ""
                bugs.append({
                    "title": str(title)[:300],
                    "severity": severity,
                    "reproduction_steps": [str(s)[:300] for s in steps if s] if isinstance(steps, list) else [],
                    "expected": str(item.get("expected") or "")[:500],
                    "actual": str(actual)[:1000],
                })
            elif isinstance(item, str):
                bugs.append({"title": item[:300], "severity": "medium",
                             "reproduction_steps": [], "expected": "", "actual": ""})

    return {
        "verdict": _verdict(raw.get("verdict")),
        "summary": str(raw.get("summary") or ""),
        "test_results": test_results,
        "bugs": bugs,
        "recommendation": str(raw.get("recommendation") or ""),
    }


def _call_agent(
    db: Session,
    mgr: ProviderManager,
    project: Project,
    role: str,
    user_content: str,
    *,
    extra_meta: dict[str, Any] | None = None,
    workflow_id: str | None = None,
    parser: Callable[[dict[str, Any]], Any] | None = None,
    repair_hint: str = "",
    max_repairs: int = 1,
) -> Any:
    cfg = _agent_cfg(db, role)
    system = {
        "pm": _agent_prompt(cfg, PM_SYSTEM_PROMPT, "pm"),
        "fullstack": _agent_prompt(cfg, FULLSTACK_SYSTEM_PROMPT, "fullstack"),
        "qa": _agent_prompt(cfg, QA_SYSTEM_PROMPT, "qa"),
    }[role]
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_content},
    ]
    exec_row = Execution(
        workflow_id=workflow_id or "system", agent_role=role, status="running",
        input_ref=user_content[:1000],
    )
    db.add(exec_row)
    db.commit()

    policy = project.policy.data_policy if project.policy else "local_first"
    temperature = float((cfg.parameters or {}).get("temperature", 0.2))
    result: Any = None
    resp = None
    try:
        for attempt in range(1 + max(0, max_repairs)):
            request = LLMRequest(
                model=cfg.model,
                messages=messages,
                temperature=temperature if attempt == 0 else 0.0,
                json_mode=True,
                metadata={"agent_role": role, "workflow_id": workflow_id,
                          "repair_attempt": attempt, **(extra_meta or {})},
            )
            resp = mgr.generate(db, cfg, request, project_policy=policy, execution_id=exec_row.id)
            try:
                data = _extract_json(resp.text)
                result = parser(data) if parser else data
                break
            except Exception as exc:
                if attempt >= max_repairs:
                    raise
                hint = repair_hint or f"Skema yang diminta:\n{OUTPUT_CONTRACTS.get(role, '')}"
                messages = [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_content},
                    {"role": "assistant", "content": resp.text[:4000]},
                    {"role": "user", "content": (
                        f"Output sebelumnya tidak valid: {str(exc)[:600]}\n"
                        f"Perbaiki. Kembalikan HANYA satu JSON object valid tanpa teks lain.\n{hint}"
                    )},
                ]
    except Exception:
        exec_row.status = "failed"
        exec_row.finished_at = utcnow()
        db.commit()
        raise
    exec_row.status = "completed"
    exec_row.finished_at = utcnow()
    exec_row.output_ref = (resp.text if resp else "")[:4000]
    db.commit()
    return result


# ---------------------------------------------------------------- PM Agent
_PM_FIELD_ALIASES = {
    "project": "project_brief",
    "brief": "project_brief",
    "project_summary": "project_brief",
    "summary": "project_brief",
    "task_list": "tasks",
    "taskList": "tasks",
    "plan": "tasks",
    "requirement_list": "requirements",
    "goals": "requirements",
}


def _normalize_pm_plan(raw: dict[str, Any]) -> dict[str, Any]:
    """Map common LLM key aliases onto the PMPlan schema before validation."""
    if not isinstance(raw, dict):
        return raw
    data = dict(raw)
    for src, dst in _PM_FIELD_ALIASES.items():
        if dst not in data and src in data and not isinstance(data[src], (int, float, bool)):
            data[dst] = data.pop(src)
    for key in ("requirements", "tasks", "risks"):
        if data.get(key) is None:
            data[key] = []
    return data


def _parse_pm_plan(text: str) -> PMPlan:
    return PMPlan.model_validate(_normalize_pm_plan(_extract_json(text)))


PM_REPAIR_ATTEMPTS = 2


def run_pm_plan(db: Session, mgr: ProviderManager, workflow: Workflow, project: Project) -> PMPlan:
    cfg = _agent_cfg(db, "pm")
    user = (
        f"Project: {project.name}\nDescription: {project.description}\nStack: {project.stack}\n"
        f"Instructions: {project.instructions}\n\nUser request:\n{workflow.prompt}\n\n"
        "Produce the structured plan JSON now."
    )
    exec_row = Execution(workflow_id=workflow.id, agent_role="pm", status="running", input_ref=user[:1000])
    db.add(exec_row)
    db.commit()

    policy = project.policy.data_policy if project.policy else "local_first"
    system = _agent_prompt(cfg, PM_SYSTEM_PROMPT, "pm")
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    temperature = float((cfg.parameters or {}).get("temperature", 0.2))
    plan: PMPlan | None = None
    resp = None
    try:
        for attempt in range(1 + PM_REPAIR_ATTEMPTS):
            request = LLMRequest(
                model=cfg.model,
                messages=messages,
                temperature=temperature if attempt == 0 else 0.0,
                json_mode=True,
                metadata={"agent_role": "pm", "workflow_id": workflow.id, "repair_attempt": attempt},
            )
            resp = mgr.generate(db, cfg, request, project_policy=policy, execution_id=exec_row.id)
            try:
                plan = _parse_pm_plan(resp.text)
                break
            except Exception as exc:
                if attempt >= PM_REPAIR_ATTEMPTS:
                    raise
                # Ask the model to repair its own output with the concrete validation error.
                messages = [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": resp.text[:4000]},
                    {
                        "role": "user",
                        "content": (
                            f"Output sebelumnya tidak valid: {str(exc)[:600]}\n"
                            "Perbaiki. Kembalikan HANYA satu JSON object valid tanpa teks lain, "
                            f"dengan skema persis:\n{PM_JSON_SCHEMA}"
                        ),
                    },
                ]
        assert plan is not None
    except Exception:
        exec_row.status = "failed"
        exec_row.finished_at = utcnow()
        db.commit()
        raise
    exec_row.status = "completed"
    exec_row.finished_at = utcnow()
    exec_row.output_ref = (resp.text if resp else "")[:4000]
    db.commit()
    return plan


def persist_plan(db: Session, workflow: Workflow, plan: PMPlan) -> list[Task]:
    """Replace draft tasks with the approved PM task list."""
    for t in list(workflow.tasks):
        db.delete(t)
    db.flush()
    title_to_id: dict[str, str] = {}
    created: list[Task] = []
    for order, prop in enumerate(plan.tasks, 1):
        task = Task(
            workflow_id=workflow.id,
            title=prop.title,
            description=prop.description,
            owner_agent=prop.owner_agent,
            status="todo",
            priority=prop.priority,
            order=order,
            dependencies=[],
            acceptance_criteria=prop.acceptance_criteria or ["Task selesai dan terverifikasi"],
        )
        db.add(task)
        db.flush()  # get id
        for dep_title in prop.dependencies:
            dep_id = title_to_id.get(dep_title)
            if dep_id:
                task.dependencies = [*task.dependencies, dep_id]
        title_to_id[prop.title] = task.id
        created.append(task)
    workflow.plan = plan.model_dump()
    db.commit()
    return created


# ---------------------------------------------------------- Fullstack Agent
def _format_workspace_context(guard: WorkspaceGuard, query: str) -> str:
    context = guard.build_context(query)
    files = guard.list_files()
    paths = [str(f["path"]) for f in files]
    shown_paths = ", ".join(paths[:80]) + (" ..." if len(paths) > 80 else "")
    blocks = []
    for item in context.get("files", []):
        marker = " (truncated)" if item.get("truncated") else ""
        blocks.append(f"--- FILE: {item['path']}{marker} ---\n{item['content']}")
    context_text = "\n\n".join(blocks) if blocks else "(tidak ada file teks yang dapat dibaca)"
    return (
        f"Workspace files ({context.get('total_files', len(paths))} total): {shown_paths or '(kosong)'}\n\n"
        f"Relevant existing file contents (read-only context):\n{context_text}"
    )


def _slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return (s or "task")[:40]


def latest_qa_bugs(db: Session, workflow_id: str) -> list[dict[str, Any]]:
    report = (
        db.query(QAReport)
        .filter(QAReport.workflow_id == workflow_id)
        .order_by(QAReport.created_at.desc(), QAReport.id.desc())
        .first()
    )
    return list(report.bugs or []) if report else []


def run_fullstack_task(
    db: Session, mgr: ProviderManager, workflow: Workflow, project: Project, task: Task,
    *, is_fix: bool = False, should_stop: Callable[[], bool] | None = None,
) -> ImplementationReport:
    scope = WorkspaceScope(project)
    # Demo provider uses deterministic output; real providers generate via JSON.
    cfg = _agent_cfg(db, "fullstack")
    bugs = latest_qa_bugs(db, workflow.id) if is_fix else []

    if _is_demo_provider(db, cfg):
        filename = f"dovia_generated/{task.order:02d}_{_slug(task.title)}.py"
        content = (
            f'"""Generated by DOVIA Fullstack Agent (demo implementation).\n\nTask: {task.title}\n"""\n\n'
            f"TASK_ID = {task.id!r}\n"
            f"TITLE = {task.title!r}\n"
            f"STATUS = 'implemented'\n\n"
            f"def main() -> dict:\n"
            f"    return {{'task_id': TASK_ID, 'title': TITLE, 'status': STATUS}}\n"
        )
        files = [{"path": filename, "content": content}]
        if is_fix:
            # Deterministic demo remediation artifact so QA re-verification can turn green.
            files.append({
                "path": "dovia_generated/fixed.flag",
                "content": (
                    f"fix_iteration={workflow.iteration}\n"
                    f"task_id={task.id}\n"
                    f"bugs_addressed={len(bugs)}\n"
                ),
            })
        data: dict[str, Any] = {
            "summary": (f"Perbaikan demo untuk task: {task.title} ({len(bugs)} bug QA)" if is_fix
                        else f"Implementasi demo untuk task: {task.title}"),
            "files": files,
            "known_limitations": ["Demo provider menghasilkan implementasi placeholder"],
        }
    else:
        bug_text = "\n".join(f"- [{b.get('severity')}] {b.get('title')}: {b.get('actual', '')}" for b in bugs) or "- (tidak ada detail bug)"
        query = " ".join([
            task.title, task.description, *[str(c) for c in (task.acceptance_criteria or [])],
        ])
        base_prompt = (
            f"Project: {project.name}. Stack: {project.stack}.\n"
            f"Project instructions: {project.instructions or '-'}\n"
            f"Task: {task.title}\nDescription: {task.description}\n"
            f"Acceptance criteria: {task.acceptance_criteria}\n\n"
            f"{_format_workspace_context(scope.guard, query)}\n\n"
            + (f"QA bug report yang harus diperbaiki:\n{bug_text}\n" if is_fix else "")
            + "Return the JSON now. Prefer edits for minimal changes to existing files; use files for new files or full rewrites."
        )
        data = _call_agent(
            db, mgr, project, "fullstack", base_prompt, workflow_id=workflow.id,
            parser=_normalize_fullstack, repair_hint="Skema: " + FULLSTACK_JSON_SCHEMA,
        )

    written: list[dict[str, str]] = []
    edit_errors: list[str] = []
    tx = WorkspaceTransaction(scope.guard)

    def _apply_changes(payload: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
        applied: list[dict[str, str]] = []
        errors: list[str] = []
        edits_list = payload.get("edits", [])
        if isinstance(edits_list, list):
            for change in edits_list:
                if not isinstance(change, dict):
                    continue
                rel = str(change.get("path", "")).strip()
                old_text = change.get("old", "")
                new_text = change.get("new", "")
                replace_all = bool(change.get("replace_all", False))
                if not rel or not isinstance(old_text, str) or not old_text or not isinstance(new_text, str):
                    continue
                try:
                    tx.capture(rel)
                    res = scope.guard.apply_edit(rel, old_text, new_text, replace_all=replace_all)
                except WorkspaceError as exc:
                    errors.append(f"{rel}: {exc}")
                    continue
                applied.append({"path": rel, "action": "modified", "summary": f"edit; backup={res.backup_path}"})

        files_list = payload.get("files", [])
        if isinstance(files_list, list):
            for change in files_list:
                if not isinstance(change, dict):
                    continue
                rel = str(change.get("path", "")).strip()
                content = change.get("content", "")
                if not rel or not isinstance(content, str):
                    continue
                try:
                    existed = scope.guard.resolve(rel).exists()
                    tx.capture(rel)
                    res = scope.guard.write_file(rel, content, overwrite=True)
                except WorkspaceError as exc:
                    errors.append(f"{rel}: {exc}")
                    continue
                applied.append({
                    "path": rel,
                    "action": "modified" if existed else "added",
                    "summary": f"backup={res.backup_path}",
                })
        return applied, errors

    try:
        written, edit_errors = _apply_changes(data)
        if not _is_demo_provider(db, cfg) and edit_errors and not written:
            # One repair attempt with the concrete rejection reasons and fresh file context.
            fresh_query = " ".join([
                task.title, task.description, *[str(c) for c in (task.acceptance_criteria or [])],
            ])
            repair_prompt = (
                f"{base_prompt}\n\nEdit sebelumnya ditolak:\n" + "\n".join(edit_errors[:6]) +
                "\n\nIsi file terbaru (gunakan teks `old` yang persis ada di bawah):\n" +
                _format_workspace_context(scope.guard, fresh_query) +
                "\n\nKembalikan JSON perbaikan. Utamakan `files` berisi isi lengkap file jika ragu dengan teks lama."
            )
            data = _call_agent(
                db, mgr, project, "fullstack", repair_prompt, workflow_id=workflow.id,
                parser=_normalize_fullstack, repair_hint="Skema: " + FULLSTACK_JSON_SCHEMA,
                extra_meta={"repair_stage": "apply"},
            )
            written, edit_errors = _apply_changes(data)
            if edit_errors and not written:
                raise WorkspaceError("Fullstack edit ditolak: " + "; ".join(edit_errors[:3]))
        if should_stop is not None and should_stop():
            raise TaskInterrupted(f"Task dihentikan sebelum commit: {task.title}")
        tx.commit()
    except BaseException:
        tx.rollback()
        raise

    limitations = [str(x) for x in (data.get("known_limitations") or [])]
    if edit_errors and written:
        limitations.extend(f"Edit dilewati: {err}" for err in edit_errors[:5])

    report = ImplementationReport(
        task_id=task.id,
        summary=str(data.get("summary", "Implementasi selesai")),
        changed_files=written,  # type: ignore[arg-type]
        known_limitations=limitations,
    )
    for item in written:
        db.add(Artifact(
            workflow_id=workflow.id, task_id=task.id, type="file", path_or_ref=item["path"],
        ))
    db.add(Artifact(
        workflow_id=workflow.id, task_id=task.id, type="implementation_report",
        path_or_ref=report.model_dump_json()[:4000],
    ))
    db.commit()
    return report


def _is_demo_provider(db: Session, cfg: AgentConfig) -> bool:
    from .models import ProviderConfig

    prov = db.get(ProviderConfig, cfg.provider_id)
    return prov is not None and prov.type == "demo"


# --------------------------------------------------------------- QA Agent
def run_qa(
    db: Session,
    mgr: ProviderManager,
    workflow: Workflow,
    project: Project,
    task: Task | None = None,
) -> QAReportSchema:
    scope = WorkspaceScope(project)
    task_ids = [task.id] if task else [t.id for t in workflow.tasks]
    # Evidence: changed artifacts for this workflow
    artifacts = db.query(Artifact).filter(
        Artifact.workflow_id == workflow.id, Artifact.type == "file"
    ).all()
    changed = [a.path_or_ref for a in artifacts]

    command_results: list[dict[str, Any]] = []
    for cmd_str in list(project.policy.allowed_commands) if project.policy else []:
        try:
            command_results.append(scope.runner.run(split_command(cmd_str), timeout=180))
        except Exception as exc:  # command not allowed or failed to launch
            command_results.append({"command": [cmd_str], "returncode": -1, "stdout": "", "stderr": str(exc), "outcome": "error"})

    criterion_missing: list[str] = []
    for tid in task_ids:
        t = db.get(Task, tid)
        if t and not t.acceptance_criteria:
            criterion_missing.append(t.id)

    file_missing = [p for p in changed if not scope.guard.resolve(p).is_file()]

    bugs: list[BugReport] = []
    test_results: list[TestResult] = []
    for c in command_results:
        outcome = c.get("outcome", "error")
        name = " ".join(c.get("command", []))
        test_results.append(TestResult(
            name=name, command=name, outcome=outcome if outcome in ("pass", "fail", "skipped", "error") else "error",
            detail=(c.get("stderr") or c.get("stdout") or "")[:400],
        ))
        if outcome != "pass":
            bugs.append(BugReport(
                title=f"Command gagal: {name}", severity="high",
                reproduction_steps=[f"Jalankan: {name}"], expected="Exit code 0",
                actual=f"Exit code {c.get('returncode')}: {(c.get('stderr') or c.get('stdout') or '')[:200]}",
            ))
    for p in file_missing:
        bugs.append(BugReport(
            title=f"File hasil implementasi hilang: {p}", severity="critical",
            reproduction_steps=[f"Periksa file {p} di workspace"], expected="File ada", actual="File tidak ditemukan",
        ))
    if not changed:
        bugs.append(BugReport(
            title="Tidak ada perubahan implementasi", severity="high",
            reproduction_steps=["Periksa artefak workflow"], expected="Minimal satu file berubah", actual="Tidak ada file",
        ))

    failed = bool(bugs)
    verdict = "fail" if failed else "pass"

    # For real providers, let the QA model review evidence; demo provider returns deterministic report.
    cfg = _agent_cfg(db, "qa")
    if not _is_demo_provider(db, cfg):
        prompt = (
            f"Project: {project.name}\nAcceptance criteria (tasks): "
            f"{[(t.title, t.acceptance_criteria) for t in workflow.tasks]}\n"
            f"Changed files: {changed}\nCommand results: {_trim_command_results(command_results)}\n"
            "Return the QA report JSON."
        )
        try:
            report = _call_agent(
                db, mgr, project, "qa", prompt, workflow_id=workflow.id,
                parser=lambda raw: QAReportSchema.model_validate(_normalize_qa_report(raw)),
                repair_hint="Skema QAReportSchema: " + QA_JSON_SCHEMA,
            )
            # Never allow Pass when hard evidence shows failures; preserve the model's
            # analysis while merging concrete deterministic evidence.
            if failed:
                report.verdict = "fail"
                existing_results = {r.name for r in report.test_results}
                for tr in test_results:
                    if tr.name not in existing_results:
                        report.test_results.append(tr)
                existing_bugs = {b.title for b in report.bugs}
                for bug in bugs:
                    if bug.title not in existing_bugs:
                        report.bugs.append(bug)
            if not report.summary:
                report.summary = "Ditemukan masalah" if failed else "Verifikasi QA selesai"
            if not report.recommendation:
                report.recommendation = "Perbaiki temuan" if failed else "Lanjut final review"
        except Exception:
            report = QAReportSchema(
                verdict=verdict, summary="QA fallback deterministic", test_results=test_results,
                bugs=bugs, recommendation="Perbaiki temuan" if failed else "Lanjut final review",
            )
    else:
        report = QAReportSchema(
            verdict=verdict,
            summary="Semua test dan file evidence valid" if not failed else f"Ditemukan {len(bugs)} masalah",
            test_results=test_results,
            bugs=bugs,
            recommendation="Lanjut final review" if not failed else "Kirim bug report ke Fullstack",
        )

    report.bugs = _dedupe_bugs(report.bugs)
    report.test_results = _dedupe_test_results(report.test_results)

    # End any read transaction opened before the (potentially long) command run so
    # the write below does not fail with SQLITE_BUSY_SNAPSHOT under WAL.
    db.commit()
    row = QAReport(
        task_id=task.id if task else None,
        workflow_id=workflow.id,
        verdict=report.verdict,
        summary=report.summary,
        test_results=[r.model_dump() for r in report.test_results],
        bugs=[b.model_dump() for b in report.bugs],
        evidence_ref=report.model_dump_json()[:4000],
    )
    db.add(row)
    db.commit()
    return report
