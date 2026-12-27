"""LLM Provider Manager + secret storage + fallback policy (PRD §18, DOV-030..040)."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import ProviderConfig, UsageRecord
from .adapters import AnthropicProvider, GeminiProvider, OllamaProvider, OpenAICompatibleProvider
from .base import LLMRequest, LLMResponse, ProviderError
from .demo import DemoProvider
from .secrets import SecretStore

# Models available for selection when provider discovery is unavailable.
DEFAULT_MODELS: dict[str, list[str]] = {
    "demo": ["demo-local"],
    "9router": [],
    "direct": ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini", "claude-3-5-sonnet"],
    "openai_compatible": ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini"],
    "anthropic": ["claude-sonnet-4-5", "claude-3-5-sonnet"],
    "gemini": ["gemini-2.5-flash", "gemini-2.5-pro"],
    "ollama": ["llama3.1", "qwen2.5-coder", "mistral"],
}

DEFAULT_ENDPOINTS: dict[str, str] = {
    "direct": "https://api.openai.com/v1",
    "openai_compatible": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "ollama": "http://127.0.0.1:11434",
}

# Provider aliases accepted from API/UI for convenience.
TYPE_ALIASES: dict[str, str] = {
    "openai": "direct",
    "openai_compatible": "openai_compatible",
    "claude": "anthropic",
    "anthropic": "anthropic",
    "google": "gemini",
    "gemini": "gemini",
    "9router": "9router",
}

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def normalize_provider_type(value: str) -> str:
    key = (value or "").strip().lower()
    return TYPE_ALIASES.get(key, key)


def adapter_type(provider_type: str) -> str:
    if provider_type in ("direct", "openai_compatible", "9router"):
        return "openai"
    return provider_type


def is_loopback_url(url: str) -> bool:
    try:
        host = urlparse(url).hostname
    except Exception:
        return False
    return host in LOOPBACK_HOSTS


class ProviderManager:
    def __init__(self, settings: Settings | None = None) -> None:
        from ..config import resolve_settings

        self.settings = settings or resolve_settings()
        self.secrets = SecretStore(self.settings.secrets_path)

    def _secret(self, cfg: ProviderConfig) -> str | None:
        return self.secrets.get(cfg.credential_ref) if cfg.credential_ref else None

    def _build_adapter(self, cfg: ProviderConfig) -> Any:
        secret = self._secret(cfg)
        ptype = normalize_provider_type(cfg.type)
        timeout = self.settings.provider_timeout_seconds
        if ptype == "9router":
            return OpenAICompatibleProvider(
                cfg.id, "9router", cfg.endpoint or self.settings.router9_url, secret, timeout
            )
        if ptype == "ollama":
            return OllamaProvider(cfg.endpoint or "http://127.0.0.1:11434", timeout=max(timeout, 120.0))
        if ptype in ("direct", "openai_compatible"):
            if not cfg.endpoint:
                raise ProviderError("config_error", "Endpoint provider belum diatur", retryable=False)
            return OpenAICompatibleProvider(cfg.id, ptype, cfg.endpoint, secret, timeout)
        if ptype == "anthropic":
            return AnthropicProvider(
                cfg.id, cfg.endpoint or DEFAULT_ENDPOINTS["anthropic"], secret, timeout=max(timeout, 120.0)
            )
        if ptype == "gemini":
            return GeminiProvider(
                cfg.id, cfg.endpoint or DEFAULT_ENDPOINTS["gemini"], secret, timeout=max(timeout, 120.0)
            )
        if ptype == "demo":
            return DemoProvider()
        raise ProviderError("config_error", f"Provider type tidak dikenal: {cfg.type}", retryable=False)

    def get_provider(self, db: Session, provider_id: str) -> ProviderConfig:
        cfg = db.get(ProviderConfig, provider_id)
        if cfg is None:
            cfg = db.scalar(select(ProviderConfig).where(ProviderConfig.type == provider_id))
        if cfg is None:
            raise ProviderError("config_error", f"Provider belum dikonfigurasi: {provider_id}", retryable=False)
        if not cfg.enabled:
            raise ProviderError("provider_disabled", f"Provider dinonaktifkan: {provider_id}", retryable=False)
        return cfg

    def resolve_model(self, cfg: ProviderConfig, requested_model: str = "") -> str:
        ptype = normalize_provider_type(cfg.type)
        model = (requested_model or "").strip()
        if model == "demo-local" and ptype != "demo":
            # Stale override left over after switching an agent from the Demo
            # provider to a real provider: treat as unset and inherit the default.
            model = ""
        default = (cfg.default_model or "").strip()
        if not model:
            model = default
        if not model:
            if ptype == "demo":
                return "demo-local"
            raise ProviderError(
                "config_error",
                f"Model belum diatur untuk provider {cfg.name or cfg.id}; pilih default model provider atau override per agent",
                retryable=False,
            )
        cached = [str(m) for m in (cfg.models_cache or [])]
        if ptype == "9router" and cached and model not in cached and model != default:
            raise ProviderError(
                "model_not_found",
                f"Model '{model}' tidak ada di daftar model {cfg.name or '9Router'}; "
                "pilih default model provider atau kosongkan override agent, lalu Discover ulang bila perlu",
                retryable=False,
            )
        return model

    def _local_only_allowed(self, cfg: ProviderConfig, model: str) -> bool:
        ptype = normalize_provider_type(cfg.type)
        if ptype in ("ollama", "demo"):
            return True
        if ptype == "9router":
            endpoint = cfg.endpoint or self.settings.router9_url
            allowlist = [str(m) for m in (cfg.local_models or [])]
            return is_loopback_url(endpoint) and model in allowlist
        return False

    def resolve_for_agent(
        self,
        db: Session,
        agent_cfg: Any,
        project_policy: str = "local_first",
        requested_model: str | None = None,
    ) -> tuple[ProviderConfig, list[tuple[ProviderConfig, str | None]]]:
        """Return (primary, fallbacks) following policy. No silent fallback."""
        primary = self.get_provider(db, agent_cfg.provider_id)
        fallbacks: list[tuple[ProviderConfig, str | None]] = []
        model = requested_model if requested_model is not None else getattr(agent_cfg, "model", "")
        effective_model = self.resolve_model(primary, model) if project_policy == "local_only" else (model or "")
        if project_policy == "local_only":
            if not self._local_only_allowed(primary, effective_model):
                raise ProviderError(
                    "policy_violation",
                    "Project policy local_only: provider/model tidak diizinkan (gunakan Ollama/demo atau allowlist model lokal 9Router loopback)",
                    retryable=False,
                )
            return primary, fallbacks
        if primary.type == "9router" and self.settings.direct_fallback_enabled:
            params = getattr(agent_cfg, "parameters", None) or {}
            direct_model = params.get("direct_model")
            direct = db.scalar(
                select(ProviderConfig).where(ProviderConfig.type == "direct", ProviderConfig.enabled.is_(True))
            )
            if direct and direct.credential_ref and self.secrets.get(direct.credential_ref) and direct_model:
                fallbacks.append((direct, str(direct_model)))
        return primary, fallbacks

    def generate(
        self,
        db: Session,
        agent_cfg: Any,
        request: LLMRequest,
        *,
        project_policy: str = "local_first",
        execution_id: str | None = None,
    ) -> LLMResponse:
        import time

        primary, fallbacks = self.resolve_for_agent(
            db, agent_cfg, project_policy, requested_model=request.model
        )
        last_error: ProviderError | None = None
        attempts = 1 + max(0, int(self.settings.provider_retry_attempts))
        for cfg, model_override in [(primary, None), *fallbacks]:
            effective_model = model_override or self.resolve_model(cfg, request.model)
            req = LLMRequest(
                model=effective_model, messages=request.messages,
                temperature=request.temperature, max_tokens=request.max_tokens,
                json_mode=request.json_mode, metadata=request.metadata,
            )
            try:
                adapter = self._build_adapter(cfg)
                for attempt in range(attempts):
                    try:
                        resp = adapter.generate(req)
                        self._record_usage(db, execution_id, resp)
                        return resp
                    except ProviderError as exc:
                        last_error = exc
                        if not exc.retryable or attempt == attempts - 1:
                            if not exc.retryable:
                                raise
                            break
                        time.sleep(self.settings.provider_retry_backoff_seconds * (attempt + 1))
            except ProviderError as exc:
                last_error = exc
                if not exc.retryable:
                    raise
                continue
        raise last_error or ProviderError("provider_unavailable", "Tidak ada provider tersedia", retryable=False)

    def _record_usage(self, db: Session, execution_id: str | None, resp: LLMResponse) -> None:
        db.add(UsageRecord(
            execution_id=execution_id,
            provider_id=resp.provider,
            model=resp.model,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            estimated_cost=resp.estimated_cost,
        ))
        db.commit()

    def discover_models(self, cfg: ProviderConfig) -> list[str]:
        try:
            adapter = self._build_adapter(cfg)
            models = adapter.list_models()
            return list(models or [])
        except ProviderError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise ProviderError("unknown", f"Gagal mengambil daftar model: {exc}", retryable=False) from exc

    def test_connection(self, cfg: ProviderConfig, model: str | None = None) -> dict[str, Any]:
        try:
            adapter = self._build_adapter(cfg)
            ptype = normalize_provider_type(cfg.type)
            chosen = (model or cfg.default_model or "").strip()
            if not chosen and cfg.models_cache:
                cached = [str(m) for m in cfg.models_cache]
                if ptype == "9router":
                    # Prefer a user-configured combo/auto name when available.
                    for candidate in ("dovia-default", "auto"):
                        if candidate in cached:
                            chosen = candidate
                            break
                if not chosen and ptype != "9router":
                    chosen = cached[0] if cached else ""
            if not chosen:
                chosen = self._default_model_for(ptype) or ""
            if not chosen and ptype == "9router":
                models = adapter.list_models()
                return {
                    "ok": True, "provider": ptype, "model": None,
                    "models_count": len(models), "detail": "Daftar model 9Router terambil; pilih default model untuk uji chat.",
                }
            if not chosen:
                raise ProviderError("config_error", "Model belum diatur untuk test koneksi", retryable=False)
            resp = adapter.generate(LLMRequest(
                model=chosen,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=8,
            ))
            return {"ok": True, "model": resp.model, "provider": ptype}
        except ProviderError as exc:
            return {"ok": False, "code": exc.code, "message": exc.message}
        except Exception as exc:  # pragma: no cover - defensive
            return {"ok": False, "code": "unknown", "message": str(exc)}

    @staticmethod
    def _default_model_for(provider_type: str) -> str | None:
        models = DEFAULT_MODELS.get(normalize_provider_type(provider_type)) or []
        return models[0] if models else None


def ensure_defaults(db: Session, settings: Settings | None = None) -> None:
    """Seed demo provider + three agent configs + default project policy."""
    from ..config import resolve_settings

    settings = settings or resolve_settings()
    from ..models import AgentConfig

    if db.scalar(select(ProviderConfig).where(ProviderConfig.type == "demo")) is None:
        db.add(ProviderConfig(
            id="DOV-PRV-DEMO", type="demo", name="Demo Local (tanpa API key)",
            endpoint="", default_model="demo-local", credential_ref=None, enabled=True,
        ))
    roles = {
        "pm": ("Demo Local", "demo-local"),
        "fullstack": ("Demo Local", "demo-local"),
        "qa": ("Demo Local", "demo-local"),
    }
    for role, (_prompt, model) in roles.items():
        if db.scalar(select(AgentConfig).where(AgentConfig.role == role)) is None:
            db.add(AgentConfig(
                role=role, provider_id="DOV-PRV-DEMO", model=model,
                prompt="", parameters={"temperature": 0.2},
                tool_permissions=_default_tool_permissions(role), enabled=True,
            ))
    db.commit()


def _default_tool_permissions(role: str) -> dict[str, Any]:
    if role == "pm":
        return {"read_files": True, "write_files": False, "run_commands": False}
    if role == "qa":
        return {"read_files": True, "write_files": False, "run_commands": ["test", "lint"]}
    return {"read_files": True, "write_files": True, "run_commands": ["test", "lint", "build"]}
