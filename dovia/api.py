"""FastAPI application factory for DOVIA (PRD §21)."""
from __future__ import annotations

import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlparse

from fastapi import (
    BackgroundTasks,
    Body,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import __version__, orchestrator
from .config import Settings, get_settings, set_runtime_settings
from .db import get_db, init_engine, new_session
from .detect import inspect_project
from .events import bus
from .models import (
    AgentConfig,
    Approval,
    Artifact,
    Event,
    Project,
    ProviderConfig,
    QAReport,
    Task,
    UsageRecord,
    Workflow,
    WorkflowRun,
)
from .providers import DEFAULT_ENDPOINTS, ProviderManager, ensure_defaults, normalize_provider_type
from .providers.base import ProviderError
from .schemas import (
    AgentConfigUpdate,
    ApprovalDecision,
    GitCommitRequest,
    ProjectCreate,
    ProjectUpdate,
    ProviderCreate,
    ProviderUpdate,
    WorkflowCreate,
)
from .services import (
    ProjectValidationError,
    browse_directories,
    create_default_project_if_none,
    create_project,
    project_to_dict,
)

_ALLOWED_ORIGIN_HOSTS = {"127.0.0.1", "localhost", "::1", "testserver"}
_ALLOWED_LOCAL_CLIENTS = {"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1", "testclient"}


def _origin_ok(origin: str | None) -> bool:
    if not origin:
        return True
    try:
        host = urlparse(origin).hostname
    except Exception:
        return False
    return host in _ALLOWED_ORIGIN_HOSTS


def _local_client(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in _ALLOWED_LOCAL_CLIENTS


def _host_ok(host_header: str | None, settings: Settings) -> bool:
    """Reject DNS-rebinding requests whose Host header is not loopback/local."""
    if not host_header:
        return False
    host = host_header.strip().lower()
    if host.startswith("["):
        host = host[1:].split("]", 1)[0]
    else:
        host = host.split(":", 1)[0]
    allowed = set(_ALLOWED_ORIGIN_HOSTS)
    allowed.add(settings.host.lower())
    return host in allowed


def _workflow_out(db: Session, wf: Workflow) -> dict[str, Any]:
    qa_rows = db.scalars(select(QAReport).where(QAReport.workflow_id == wf.id).order_by(QAReport.created_at)).all()
    return {
        "id": wf.id,
        "project_id": wf.project_id,
        "prompt": wf.prompt,
        "status": wf.status,
        "current_node": wf.current_node,
        "progress": wf.progress,
        "iteration": wf.iteration,
        "plan": wf.plan,
        "final_summary": wf.final_summary,
        "error_message": wf.error_message,
        "control_action": wf.control_action,
        "control_requested_at": wf.control_requested_at,
        "run_id": wf.run_id,
        "run_thread_id": wf.run_thread_id,
        "run_active": bool(
            wf.run_lease_until
            and wf.run_lease_until > time.time()
            and wf.status in orchestrator._ACTIVE_EXEC_STATUSES
        ),
        "created_at": wf.created_at,
        "updated_at": wf.updated_at,
        "tasks": [
            {
                "id": t.id, "workflow_id": t.workflow_id, "title": t.title,
                "description": t.description, "owner_agent": t.owner_agent,
                "status": t.status, "priority": t.priority,
                "dependencies": t.dependencies or [],
                "acceptance_criteria": t.acceptance_criteria or [],
                "created_at": t.created_at,
            }
            for t in sorted(wf.tasks, key=lambda t: t.order)
        ],
        "approvals": [
            {
                "id": a.id, "workflow_id": a.workflow_id, "task_id": a.task_id,
                "action_type": a.action_type, "status": a.status,
                "requested_at": a.requested_at, "decided_at": a.decided_at, "note": a.note,
            }
            for a in wf.approvals
        ],
        "qa_reports": [
            {
                "id": r.id, "task_id": r.task_id, "workflow_id": r.workflow_id,
                "verdict": r.verdict, "summary": r.summary,
                "test_results": r.test_results or [], "bugs": r.bugs or [],
                "evidence_ref": r.evidence_ref, "created_at": r.created_at,
            }
            for r in qa_rows
        ],
    }


def _gateway_key(settings: Settings, db: Session) -> str | None:
    """Resolve the 9Router API key from the configured provider credential (never logged)."""
    from .providers.secrets import SecretStore

    cfg = db.scalar(
        select(ProviderConfig).where(ProviderConfig.type == "9router", ProviderConfig.enabled.is_(True))
    )
    if not cfg or not cfg.credential_ref:
        return None
    return SecretStore(settings.secrets_path).get(cfg.credential_ref)


def _provider_dict(provider: ProviderConfig, mgr: ProviderManager) -> dict[str, Any]:
    return {
        "id": provider.id,
        "type": provider.type,
        "name": provider.name,
        "endpoint": provider.endpoint,
        "default_model": provider.default_model or "",
        "models_count": len(provider.models_cache or []),
        "local_models": list(provider.local_models or []),
        "has_credential": bool(provider.credential_ref and mgr.secrets.get(provider.credential_ref)),
        "enabled": provider.enabled,
    }


_PROVIDER_NAMES = {
    "direct": "OpenAI-compatible",
    "openai_compatible": "OpenAI-compatible",
    "anthropic": "Anthropic Claude",
    "gemini": "Google Gemini",
    "ollama": "Ollama (local)",
    "9router": "9Router Gateway",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    set_runtime_settings(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.ensure_dirs()
        init_engine(settings)
        # Schema migrations (Alembic); creates or upgrades the SQLite database.
        try:
            from .migration import run_migrations

            run_migrations(settings.db_path)
        except Exception as exc:  # pragma: no cover - defensive
            import logging

            logging.getLogger("dovia").warning("migration failed, falling back to create_all: %s", exc)
            import dovia.db as db_module

            from .models import Base as ModelsBase

            ModelsBase.metadata.create_all(bind=db_module.get_engine())
        bus.set_loop(asyncio.get_running_loop())
        db = new_session()
        try:
            ensure_defaults(db, settings)
            try:
                create_default_project_if_none(db)
            except Exception as exc:  # startup should not die because of sample seed
                import logging

                logging.getLogger("dovia").warning("sample project seed skipped: %s", exc)
        finally:
            db.close()
        # Managed 9Router gateway (optional, loopback only); never crash DOVIA if it fails
        app.state.gateway_error = None
        if settings.managed_9router and settings.router9_autostart:
            try:
                from .router9 import Router9Manager

                gdb = new_session()
                try:
                    key = _gateway_key(settings, gdb)
                finally:
                    gdb.close()
                Router9Manager(settings).ensure_running(key)
            except Exception as exc:
                import logging

                logging.getLogger("dovia").warning("managed 9Router gagal dijalankan: %s", exc)
                app.state.gateway_error = str(exc)
        # Recovery after crash/restart (DOV-115)
        try:
            from .orchestrator import recover_interrupted_workflows

            rdb = new_session()
            try:
                recovered = recover_interrupted_workflows(rdb)
                app.state.recovered_workflows = recovered
            finally:
                rdb.close()
        except Exception as exc:  # pragma: no cover - defensive
            import logging

            logging.getLogger("dovia").warning("startup recovery skipped: %s", exc)
            app.state.recovered_workflows = []
        yield
        if settings.managed_9router:
            try:
                from .router9 import Router9Manager

                Router9Manager(settings).stop()  # only stops a DOVIA-started process
            except Exception:
                pass
        bus.set_loop(None)
        try:
            from .orchestrator import close_checkpointer

            close_checkpointer()
        except Exception:
            pass

    app = FastAPI(title="DOVIA", version=__version__, lifespan=lifespan)
    app.state.settings = settings

    # ---- security middleware: local-only origin validation ----
    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        if request.url.path.startswith("/api"):
            if not _host_ok(request.headers.get("host"), settings):
                return JSONResponse(status_code=403, content={"error": {"code": "forbidden_host", "message": "Host tidak diizinkan"}})
            if request.method in ("POST", "PUT", "PATCH", "DELETE"):
                origin = request.headers.get("origin")
                if not _origin_ok(origin):
                    return JSONResponse(status_code=403, content={"error": {"code": "forbidden_origin", "message": "Origin tidak diizinkan"}})
        return await call_next(request)

    # ---- health & status ----
    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/api/status")
    def status(db: Session = Depends(get_db)):
        projects = db.scalars(select(Project)).all()
        workflows = db.scalars(select(Workflow)).all()
        agents = db.scalars(select(AgentConfig)).all()
        providers = db.scalars(select(ProviderConfig)).all()
        return {
            "runtime": "online",
            "version": __version__,
            "host": settings.host,
            "port": settings.port,
            "db": str(settings.db_path),
            "projects": len(projects),
            "workflows": len(workflows),
            "agents": [{"role": a.role, "enabled": a.enabled, "model": a.model} for a in agents],
            "providers": [{"id": p.id, "type": p.type, "enabled": p.enabled} for p in providers],
            "active_project_id": db.scalars(select(Project).order_by(Project.created_at)).first().id if projects else None,
        }

    # ---- projects ----
    @app.get("/api/projects")
    def list_projects(db: Session = Depends(get_db)):
        projects = db.scalars(select(Project).order_by(Project.created_at)).all()
        return [project_to_dict(p) for p in projects]

    @app.get("/api/fs/directories")
    def fs_directories(request: Request, path: str | None = Query(default=None)):
        if not _local_client(request) or not _origin_ok(request.headers.get("origin")):
            raise HTTPException(status_code=403, detail="Endpoint hanya tersedia untuk klien lokal DOVIA")
        try:
            return browse_directories(path, settings.data_dir)
        except ProjectValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/fs/project-detect")
    def fs_project_detect(request: Request, path: str = Query(...)):
        if not _local_client(request) or not _origin_ok(request.headers.get("origin")):
            raise HTTPException(status_code=403, detail="Endpoint hanya tersedia untuk klien lokal DOVIA")
        try:
            return inspect_project(path, settings.data_dir)
        except ProjectValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/projects", status_code=201)
    def post_project(payload: ProjectCreate, db: Session = Depends(get_db)):
        try:
            project = create_project(db, payload)
        except ProjectValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return project_to_dict(project)

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        return project_to_dict(project)

    @app.patch("/api/projects/{project_id}")
    def patch_project(project_id: str, payload: ProjectUpdate, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        data = payload.model_dump(exclude_unset=True)
        for key in ("name", "description", "stack", "instructions"):
            if key in data:
                setattr(project, key, data[key])
        if project.policy:
            if "allowed_paths" in data:
                project.policy.allowed_paths = data["allowed_paths"]
            if "allowed_commands" in data:
                project.policy.allowed_commands = data["allowed_commands"]
            if "data_policy" in data:
                project.policy.data_policy = data["data_policy"]
        db.commit()
        return project_to_dict(project)

    @app.get("/api/projects/{project_id}/files")
    def project_files(project_id: str, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        from .workspace import WorkspaceError, WorkspaceGuard

        try:
            guard = WorkspaceGuard(project.workspace_path)
            return {"files": guard.list_files()}
        except WorkspaceError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/diff")
    def project_diff(project_id: str, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        from .workspace import WorkspaceError, WorkspaceGuard

        try:
            guard = WorkspaceGuard(project.workspace_path)
            return {"diffs": guard.get_diff()}
        except WorkspaceError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/git")
    def project_git(project_id: str, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        from .workspace import GitTools, WorkspaceError, WorkspaceGuard

        try:
            return GitTools(WorkspaceGuard(project.workspace_path)).status()
        except WorkspaceError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/projects/{project_id}/git/commit")
    def project_git_commit(project_id: str, payload: GitCommitRequest, db: Session = Depends(get_db)):
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        from .workspace import GitTools, WorkspaceError, WorkspaceGuard

        try:
            return GitTools(WorkspaceGuard(project.workspace_path)).commit_checkpoint(payload.message)
        except WorkspaceError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ---- agents ----
    @app.get("/api/agents")
    def list_agents(db: Session = Depends(get_db)):
        from .agents import OUTPUT_CONTRACTS, default_prompt_for

        agents = db.scalars(select(AgentConfig)).all()
        return [
            {
                "role": a.role, "provider_id": a.provider_id, "model": a.model,
                "prompt": a.prompt, "default_prompt": default_prompt_for(a.role),
                "output_contract": OUTPUT_CONTRACTS.get(a.role, ""),
                "parameters": a.parameters or {},
                "tool_permissions": a.tool_permissions or {}, "enabled": a.enabled,
            }
            for a in agents
        ]

    @app.get("/api/agents/{role}")
    def get_agent(role: str, db: Session = Depends(get_db)):
        from .agents import OUTPUT_CONTRACTS, default_prompt_for

        a = db.scalar(select(AgentConfig).where(AgentConfig.role == role))
        if not a:
            raise HTTPException(status_code=404, detail="Agent tidak ditemukan")
        return {"role": a.role, "provider_id": a.provider_id, "model": a.model, "prompt": a.prompt,
                "default_prompt": default_prompt_for(a.role),
                "output_contract": OUTPUT_CONTRACTS.get(a.role, ""),
                "parameters": a.parameters or {}, "tool_permissions": a.tool_permissions or {}, "enabled": a.enabled}

    @app.patch("/api/agents/{role}/config")
    def patch_agent(role: str, payload: AgentConfigUpdate, db: Session = Depends(get_db)):
        a = db.scalar(select(AgentConfig).where(AgentConfig.role == role))
        if not a:
            raise HTTPException(status_code=404, detail="Agent tidak ditemukan")
        data = payload.model_dump(exclude_unset=True)
        provider_id = data.get("provider_id", a.provider_id)
        prov = db.get(ProviderConfig, provider_id)
        if prov is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "config_error", "message": f"Provider tidak ditemukan: {provider_id}"},
            )
        ptype = normalize_provider_type(prov.type)
        model = data.get("model", a.model)
        model = model.strip() if isinstance(model, str) else ""
        if model == "demo-local" and ptype != "demo":
            # Switching provider must not carry the demo-only model name over.
            model = ""
        cached = [str(m) for m in (prov.models_cache or [])]
        default_model = (prov.default_model or "").strip()
        if (
            ptype == "9router"
            and model
            and cached
            and model not in cached
            and model != default_model
        ):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "model_not_found",
                    "message": (
                        f"Model '{model}' tidak ada di daftar model {prov.name or '9Router'}; "
                        "kosongkan untuk memakai default provider atau pilih dari daftar model."
                    ),
                },
            )
        data["model"] = model
        for key, value in data.items():
            setattr(a, key, value)
        db.commit()
        return {"role": a.role, "provider_id": a.provider_id, "model": a.model, "enabled": a.enabled}

    # ---- providers ----
    @app.get("/api/providers")
    def list_providers(db: Session = Depends(get_db)):
        mgr = ProviderManager(settings)
        rows = db.scalars(select(ProviderConfig)).all()
        return [_provider_dict(p, mgr) for p in rows]

    @app.post("/api/providers", status_code=201)
    def post_provider(payload: ProviderCreate, db: Session = Depends(get_db)):
        mgr = ProviderManager(settings)
        ptype = normalize_provider_type(payload.type)
        endpoint = payload.endpoint.strip()
        if not endpoint:
            endpoint = settings.router9_url if ptype == "9router" else DEFAULT_ENDPOINTS.get(ptype, "")
        cred_ref = None
        if payload.api_key:
            cred_ref = f"provider:{ptype}:{uuid.uuid4().hex[:10]}"
            mgr.secrets.set(cred_ref, payload.api_key)
        prov = ProviderConfig(
            type=ptype, name=payload.name.strip() or _PROVIDER_NAMES.get(ptype, ptype),
            endpoint=endpoint, default_model=payload.default_model.strip(),
            local_models=[str(m) for m in payload.local_models],
            credential_ref=cred_ref, enabled=payload.enabled,
        )
        db.add(prov)
        db.commit()
        db.refresh(prov)
        return _provider_dict(prov, mgr)

    @app.patch("/api/providers/{provider_id}")
    def patch_provider(provider_id: str, payload: ProviderUpdate, db: Session = Depends(get_db)):
        prov = db.get(ProviderConfig, provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider tidak ditemukan")
        mgr = ProviderManager(settings)
        data = payload.model_dump(exclude_unset=True)
        api_key = data.pop("api_key", None)
        if "default_model" in data and data["default_model"] is not None:
            data["default_model"] = data["default_model"].strip()
        if "endpoint" in data and data["endpoint"] is not None:
            data["endpoint"] = data["endpoint"].strip()
        if "local_models" in data and data["local_models"] is not None:
            data["local_models"] = [str(m) for m in data["local_models"]]
        if api_key:
            if not prov.credential_ref:
                prov.credential_ref = f"provider:{prov.type}:{uuid.uuid4().hex[:10]}"
            mgr.secrets.set(prov.credential_ref, api_key)
        for key, value in data.items():
            if value is not None:
                setattr(prov, key, value)
        db.commit()
        db.refresh(prov)
        return _provider_dict(prov, mgr)

    @app.delete("/api/providers/{provider_id}")
    def delete_provider(provider_id: str, db: Session = Depends(get_db)):
        prov = db.get(ProviderConfig, provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider tidak ditemukan")
        in_use = db.scalar(select(AgentConfig).where(AgentConfig.provider_id == provider_id))
        if in_use:
            raise HTTPException(status_code=409, detail="Provider masih dipakai konfigurasi agent")
        mc = ProviderManager(settings)
        if prov.credential_ref:
            mc.secrets.delete(prov.credential_ref)
        db.delete(prov)
        db.commit()
        return {"deleted": True, "id": provider_id}

    @app.get("/api/providers/{provider_id}/models")
    def provider_models(provider_id: str, db: Session = Depends(get_db)):
        prov = db.get(ProviderConfig, provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider tidak ditemukan")
        return {
            "provider_id": prov.id,
            "models": list(prov.models_cache or []),
            "models_count": len(prov.models_cache or []),
            "default_model": prov.default_model or "",
        }

    @app.post("/api/providers/{provider_id}/discover")
    def discover_provider_models(provider_id: str, db: Session = Depends(get_db)):
        prov = db.get(ProviderConfig, provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider tidak ditemukan")
        mgr = ProviderManager(settings)
        try:
            models = mgr.discover_models(prov)
        except ProviderError as exc:
            code = 401 if exc.code == "auth_error" else (400 if exc.code == "config_error" else 502)
            raise HTTPException(status_code=code, detail={"code": exc.code, "message": exc.message}) from exc
        prov.models_cache = models
        if not (prov.default_model or "").strip():
            if "dovia-default" in models:
                prov.default_model = "dovia-default"
            elif "auto" in models:
                prov.default_model = "auto"
            elif len(models) == 1:
                prov.default_model = models[0]
        db.commit()
        db.refresh(prov)
        return {
            "provider_id": prov.id,
            "models": models,
            "models_count": len(models),
            "default_model": prov.default_model or "",
            "cached": True,
        }

    @app.post("/api/providers/{provider_id}/test")
    def test_provider(provider_id: str, payload: dict[str, Any] | None = Body(default=None), db: Session = Depends(get_db)):
        prov = db.get(ProviderConfig, provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider tidak ditemukan")
        mgr = ProviderManager(settings)
        body = payload or {}
        model = body.get("model") if isinstance(body.get("model"), str) else None
        result = mgr.test_connection(prov, model)
        return result

    # ---- workflows ----
    @app.post("/api/workflows", status_code=201)
    def post_workflow(payload: WorkflowCreate, background: BackgroundTasks, sync: bool = Query(False), db: Session = Depends(get_db)):
        project = db.get(Project, payload.project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project tidak ditemukan")
        wf = Workflow(project_id=project.id, prompt=payload.prompt, status="draft")
        db.add(wf)
        db.commit()
        db.refresh(wf)
        if sync:
            orchestrator.start_planning(wf.id)
            db.refresh(wf)
        else:
            background.add_task(orchestrator.start_planning, wf.id)
        return _workflow_out(db, wf)

    @app.get("/api/workflows")
    def list_workflows(db: Session = Depends(get_db)):
        rows = db.scalars(select(Workflow).order_by(Workflow.created_at.desc())).all()
        return [_workflow_out(db, wf) for wf in rows]

    @app.get("/api/workflows/{workflow_id}")
    def get_workflow(workflow_id: str, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        return _workflow_out(db, wf)

    @app.post("/api/workflows/{workflow_id}/approve")
    def approve(workflow_id: str, payload: ApprovalDecision, background: BackgroundTasks, sync: bool = Query(False), db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        try:
            approval = orchestrator.approve_workflow(db, wf, payload.note)
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if sync:
            orchestrator.run_execution(wf.id)
            db.refresh(wf)
        else:
            background.add_task(orchestrator.run_execution, wf.id)
        return {"ok": True, "approval_id": approval.id, "status": wf.status}

    @app.post("/api/workflows/{workflow_id}/revise")
    def revise(workflow_id: str, payload: ApprovalDecision, background: BackgroundTasks, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        try:
            approval = orchestrator.revise_workflow(db, wf, payload.note)
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if payload.note:
            wf.prompt = f"{wf.prompt}\n\nRevisi pengguna: {payload.note}"
            db.commit()
        background.add_task(orchestrator.start_planning, wf.id)
        return {"ok": True, "approval_id": approval.id, "status": wf.status}

    @app.post("/api/workflows/{workflow_id}/reject")
    def reject(workflow_id: str, payload: ApprovalDecision, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        try:
            approval = orchestrator.reject_workflow(db, wf, payload.note)
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"ok": True, "approval_id": approval.id, "status": wf.status}

    @app.post("/api/workflows/{workflow_id}/pause")
    def pause(workflow_id: str, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        try:
            orchestrator.request_control(db, wf, "pause")
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"ok": True, "status": wf.status, "control_action": wf.control_action}

    @app.post("/api/workflows/{workflow_id}/resume")
    def resume(workflow_id: str, background: BackgroundTasks, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        if wf.status not in ("paused", "blocked", "failed"):
            raise HTTPException(status_code=409, detail="Workflow tidak dapat di-resume dari status ini")
        wf.control_action = None
        wf.control_requested_at = None
        wf.run_lease_until = None
        wf.run_owner = None
        wf.run_heartbeat_at = None
        try:
            orchestrator.transition(db, wf, "scheduled", node="resume")
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        # Reset interrupted/blocked work so the fresh execution actually re-runs it.
        for task in wf.tasks:
            if task.status in ("in_progress", "failed", "blocked"):
                task.status = "todo"
        wf.error_message = None
        wf.current_node = "resume"
        db.commit()
        background.add_task(orchestrator.run_execution, wf.id, fresh=True)
        return {"ok": True, "status": wf.status}

    @app.post("/api/workflows/{workflow_id}/cancel")
    def cancel(workflow_id: str, db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        try:
            orchestrator.request_control(db, wf, "cancel")
        except orchestrator.TransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"ok": True, "status": wf.status, "control_action": wf.control_action}

    @app.get("/api/workflows/{workflow_id}/events")
    def workflow_events(workflow_id: str, limit: int = Query(100, le=500), db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        rows = db.scalars(
            select(Event).where(Event.workflow_id == workflow_id).order_by(Event.id.desc()).limit(limit)
        ).all()
        return [
            {"id": e.id, "event_id": e.event_id, "workflow_id": e.workflow_id, "task_id": e.task_id,
             "agent_role": e.agent_role, "type": e.event_type, "payload": e.payload,
             "correlation_id": e.correlation_id, "timestamp": e.timestamp}
            for e in reversed(rows)
        ]

    @app.get("/api/workflows/{workflow_id}/checkpoints")
    def workflow_checkpoints(workflow_id: str, kind: str = Query("exec", pattern="^(exec|plan)$"), db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        from .orchestrator import list_checkpoints

        return {"workflow_id": wf.id, "kind": kind, "checkpoints": list_checkpoints(kind, wf.id)}

    @app.get("/api/workflows/{workflow_id}/runs")
    def workflow_runs(workflow_id: str, limit: int = Query(20, le=100), db: Session = Depends(get_db)):
        wf = db.get(Workflow, workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow tidak ditemukan")
        rows = db.scalars(
            select(WorkflowRun)
            .where(WorkflowRun.workflow_id == workflow_id)
            .order_by(WorkflowRun.started_at.desc())
            .limit(limit)
        ).all()
        return [
            {
                "id": r.id, "workflow_id": r.workflow_id, "kind": r.kind, "status": r.status,
                "thread_id": r.thread_id, "owner": r.owner, "started_at": r.started_at,
                "heartbeat_at": r.heartbeat_at, "lease_until": r.lease_until,
                "finished_at": r.finished_at, "error": r.error,
            }
            for r in rows
        ]

    # ---- managed 9Router gateway (DOV-034/035) ----
    @app.get("/api/gateway/status")
    def gateway_status(db: Session = Depends(get_db)):
        from .router9 import Router9Manager

        mgr = Router9Manager(settings)
        key = _gateway_key(settings, db)
        data = mgr.status(key)
        # Also report whether a credential is configured (never the value)
        data["credential_configured"] = bool(key)
        return data

    @app.post("/api/gateway/install")
    def gateway_install(payload: dict[str, Any] | None = Body(default=None), db: Session = Depends(get_db)):
        from .router9 import InstallerError, PrerequisiteError, Router9Manager

        body = payload or {}
        for key in ("version", "artifact_url", "sha256", "entrypoint"):
            value = body.get(key)
            if value is not None and not isinstance(value, str):
                raise HTTPException(status_code=422, detail=f"Field {key} harus berupa string")
        mgr = Router9Manager(settings)
        try:
            result = mgr.install(
                version=body.get("version"), artifact_url=body.get("artifact_url"),
                sha256=body.get("sha256"), entrypoint=body.get("entrypoint"),
                force=bool(body.get("force", False)),
            )
        except (InstallerError, PrerequisiteError) as exc:
            raise HTTPException(status_code=400, detail={"code": exc.code, "message": str(exc)}) from exc
        return result

    @app.post("/api/gateway/start")
    def gateway_start(db: Session = Depends(get_db)):
        from .router9 import AuthError, ManagerError, PrerequisiteError, Router9Manager

        mgr = Router9Manager(settings)
        key = _gateway_key(settings, db)
        try:
            result = mgr.start(key, validate_auth=True)
        except AuthError as exc:
            raise HTTPException(status_code=401, detail={"code": exc.code, "message": str(exc)}) from exc
        except (ManagerError, PrerequisiteError) as exc:
            raise HTTPException(status_code=400, detail={"code": exc.code, "message": str(exc)}) from exc
        return {**result, "status": mgr.status(key)}

    @app.post("/api/gateway/stop")
    def gateway_stop():
        from .router9 import Router9Manager

        mgr = Router9Manager(settings)
        result = mgr.stop()
        return {**result, "status": mgr.status(None)}

    # ---- tasks / QA / usage / events ----
    @app.get("/api/tasks")
    def list_tasks(workflow_id: str | None = None, db: Session = Depends(get_db)):
        q = select(Task).order_by(Task.created_at)
        if workflow_id:
            q = q.where(Task.workflow_id == workflow_id)
        rows = db.scalars(q).all()
        return [
            {"id": t.id, "workflow_id": t.workflow_id, "title": t.title, "description": t.description,
             "owner_agent": t.owner_agent, "status": t.status, "priority": t.priority,
             "dependencies": t.dependencies or [], "acceptance_criteria": t.acceptance_criteria or [],
             "created_at": t.created_at}
            for t in rows
        ]

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: str, db: Session = Depends(get_db)):
        t = db.get(Task, task_id)
        if not t:
            raise HTTPException(status_code=404, detail="Task tidak ditemukan")
        return {"id": t.id, "workflow_id": t.workflow_id, "title": t.title, "description": t.description,
                "owner_agent": t.owner_agent, "status": t.status, "priority": t.priority,
                "dependencies": t.dependencies or [], "acceptance_criteria": t.acceptance_criteria or [],
                "created_at": t.created_at}

    @app.get("/api/qa/reports/{report_id}")
    def get_qa_report(report_id: str, db: Session = Depends(get_db)):
        r = db.get(QAReport, report_id)
        if not r:
            raise HTTPException(status_code=404, detail="QA report tidak ditemukan")
        return {"id": r.id, "task_id": r.task_id, "workflow_id": r.workflow_id, "verdict": r.verdict,
                "summary": r.summary, "test_results": r.test_results or [], "bugs": r.bugs or [],
                "evidence_ref": r.evidence_ref, "created_at": r.created_at}

    @app.get("/api/usage")
    def get_usage(db: Session = Depends(get_db)):
        rows = db.scalars(select(UsageRecord)).all()
        return {
            "records": len(rows),
            "input_tokens": sum(r.input_tokens for r in rows),
            "output_tokens": sum(r.output_tokens for r in rows),
            "estimated_cost": None if any(r.estimated_cost is None for r in rows) else sum(r.estimated_cost or 0 for r in rows),
        }

    @app.get("/api/events")
    def recent_events(limit: int = Query(30, le=200), workflow_id: str | None = None, db: Session = Depends(get_db)):
        q = select(Event).order_by(Event.id.desc()).limit(limit)
        if workflow_id:
            q = q.where(Event.workflow_id == workflow_id)
        rows = db.scalars(q).all()
        return [
            {"event_id": e.event_id, "workflow_id": e.workflow_id, "task_id": e.task_id,
             "agent_role": e.agent_role, "type": e.event_type, "payload": e.payload,
             "correlation_id": e.correlation_id, "timestamp": e.timestamp}
            for e in reversed(rows)
        ]

    @app.get("/api/approvals")
    def list_approvals(status: str | None = "pending", db: Session = Depends(get_db)):
        q = select(Approval).order_by(Approval.requested_at.desc())
        if status:
            q = q.where(Approval.status == status)
        rows = db.scalars(q).all()
        out = []
        for a in rows:
            wf = db.get(Workflow, a.workflow_id)
            proj = db.get(Project, wf.project_id) if wf else None
            out.append({
                "id": a.id, "workflow_id": a.workflow_id, "task_id": a.task_id,
                "action_type": a.action_type, "status": a.status,
                "requested_at": a.requested_at, "decided_at": a.decided_at, "note": a.note,
                "workflow_prompt": wf.prompt if wf else None,
                "workflow_status": wf.status if wf else None,
                "project_id": proj.id if proj else None,
                "project_name": proj.name if proj else None,
                "tasks": [
                    {"title": t.title, "owner_agent": t.owner_agent, "priority": t.priority}
                    for t in sorted(wf.tasks, key=lambda t: t.order)
                ] if wf else [],
            })
        return out

    @app.get("/api/artifacts")
    def list_artifacts(workflow_id: str | None = None, db: Session = Depends(get_db)):
        q = select(Artifact).order_by(Artifact.created_at)
        if workflow_id:
            q = q.where(Artifact.workflow_id == workflow_id)
        rows = db.scalars(q).all()
        return [{"id": a.id, "workflow_id": a.workflow_id, "task_id": a.task_id, "type": a.type,
                 "path_or_ref": a.path_or_ref, "created_at": a.created_at} for a in rows]

    # ---- WebSocket ----
    @app.websocket("/ws/events")
    async def ws_events(websocket: WebSocket):
        origin = websocket.headers.get("origin")
        if not _origin_ok(origin):
            await websocket.close(code=1008)
            return
        await websocket.accept()
        queue = bus.subscribe()
        try:
            await websocket.send_json({"type": "ws.connected", "payload": {"message": "connected"}})
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=20)
                    await websocket.send_json(ev)
                except asyncio.TimeoutError:
                    await websocket.send_json({"type": "heartbeat", "payload": {}})
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            bus.unsubscribe(queue)

    # ---- static frontend ----
    frontend_dir = settings.frontend_dir
    if frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

    return app


app = create_app()
