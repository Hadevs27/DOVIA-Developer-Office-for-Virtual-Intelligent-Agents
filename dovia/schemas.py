"""Pydantic schemas / agent contracts (PRD §10.4, §21)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

AgentRole = Literal["pm", "fullstack", "qa"]


# ---------- Projects ----------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    workspace_path: str
    stack: str = ""
    instructions: str = ""
    allowed_paths: list[str] = []
    allowed_commands: list[str] = []
    data_policy: Literal["local_first", "local_only"] = "local_first"


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    stack: str | None = None
    instructions: str | None = None
    allowed_paths: list[str] | None = None
    allowed_commands: list[str] | None = None
    data_policy: Literal["local_first", "local_only"] | None = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    workspace_path: str
    stack: str
    instructions: str
    allowed_paths: list[str]
    allowed_commands: list[str]
    data_policy: str
    created_at: datetime


# ---------- Tasks ----------
class TaskProposal(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    description: str = ""
    owner_agent: AgentRole = "fullstack"
    priority: Literal["high", "medium", "low"] = "medium"
    dependencies: list[str] = []  # list of task titles (or indices) this task depends on
    acceptance_criteria: list[str] = []


class TaskOut(BaseModel):
    id: str
    workflow_id: str
    title: str
    description: str
    owner_agent: str
    status: str
    priority: str
    dependencies: list
    acceptance_criteria: list
    created_at: datetime


# ---------- PM plan ----------
class PMPlan(BaseModel):
    project_brief: str
    requirements: list[str] = []
    tasks: list[TaskProposal] = []
    risks: list[str] = []


# ---------- Implementation report ----------
class ChangedFile(BaseModel):
    path: str
    action: Literal["added", "modified", "deleted"]
    summary: str = ""


class ImplementationReport(BaseModel):
    task_id: str = ""
    summary: str
    changed_files: list[ChangedFile] = []
    commands: list[dict] = []
    known_limitations: list[str] = []


# ---------- QA ----------
class BugReport(BaseModel):
    title: str
    severity: Literal["critical", "high", "medium", "low"] = "medium"
    reproduction_steps: list[str] = []
    expected: str = ""
    actual: str = ""


class TestResult(BaseModel):
    name: str
    command: str | None = None
    outcome: Literal["pass", "fail", "skipped", "error"] = "pass"
    detail: str = ""


class QAReportSchema(BaseModel):
    verdict: Literal["pass", "fail", "blocked"] = "fail"
    summary: str = ""
    test_results: list[TestResult] = []
    bugs: list[BugReport] = []
    recommendation: str = ""


# ---------- Handoff ----------
class Handoff(BaseModel):
    workflow_id: str
    project_id: str
    task_id: str | None = None
    from_agent: AgentRole
    to_agent: AgentRole
    objective: str
    context_summary: str = ""
    acceptance_criteria: list[str] = []
    artifacts: list[str] = []
    constraints: list[str] = []
    status: Literal["submitted"] = "submitted"
    created_at: datetime


# ---------- Workflow ----------
class WorkflowCreate(BaseModel):
    project_id: str
    prompt: str = Field(min_length=3)


class ApprovalDecision(BaseModel):
    note: str = ""


class GitCommitRequest(BaseModel):
    message: str = Field(min_length=1, max_length=200)


class WorkflowOut(BaseModel):
    id: str
    project_id: str
    prompt: str
    status: str
    current_node: str | None
    progress: int
    iteration: int
    plan: dict | None = None
    final_summary: str | None = None
    error_message: str | None = None
    control_action: str | None = None
    run_id: str | None = None
    run_thread_id: str | None = None
    run_active: bool = False
    created_at: datetime
    updated_at: datetime
    tasks: list[TaskOut] = []
    approvals: list[dict] = []
    qa_reports: list[dict] = []


# ---------- Agents / Providers ----------
class AgentConfigOut(BaseModel):
    role: str
    provider_id: str
    model: str
    prompt: str
    parameters: dict
    tool_permissions: dict
    enabled: bool


class AgentConfigUpdate(BaseModel):
    provider_id: str | None = None
    model: str | None = None
    prompt: str | None = None
    parameters: dict | None = None
    tool_permissions: dict | None = None
    enabled: bool | None = None


PROVIDER_TYPES = {"direct", "openai_compatible", "anthropic", "gemini", "ollama", "9router"}
PROVIDER_TYPE_ALIASES = {
    "openai": "direct",
    "openai_compatible": "direct",
    "claude": "anthropic",
    "google": "gemini",
}


class ProviderCreate(BaseModel):
    type: str = "direct"
    name: str = ""
    endpoint: str = ""
    default_model: str = ""
    local_models: list[str] = []
    api_key: str | None = None  # stored in secret store, never persisted in DB
    enabled: bool = True

    @field_validator("type")
    @classmethod
    def _provider_type(cls, value: str) -> str:
        normalized = PROVIDER_TYPE_ALIASES.get(value.strip().lower(), value.strip().lower())
        if normalized not in PROVIDER_TYPES:
            raise ValueError(f"Provider type tidak didukung: {value}")
        return normalized


class ProviderUpdate(BaseModel):
    name: str | None = None
    endpoint: str | None = None
    default_model: str | None = None
    local_models: list[str] | None = None
    api_key: str | None = None
    enabled: bool | None = None


class ProviderOut(BaseModel):
    id: str
    type: str
    name: str
    endpoint: str
    default_model: str = ""
    models_count: int = 0
    local_models: list[str] = []
    has_credential: bool
    enabled: bool


# ---------- Events (WebSocket) ----------
class EventEnvelope(BaseModel):
    event_id: str
    type: str
    timestamp: datetime
    correlation_id: str
    payload: dict[str, Any]
