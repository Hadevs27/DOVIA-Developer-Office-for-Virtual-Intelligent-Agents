"""Typed configuration for DOVIA local runtime.

Secrets are NEVER stored in config files. They live in the secret store.
"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def data_dir_default() -> Path:
    env = os.environ.get("DOVIA_DATA_DIR")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".dovia"


class Settings(BaseSettings):
    """Application settings loaded from env / config file."""

    model_config = SettingsConfigDict(
        env_prefix="DOVIA_",
        env_file=".env",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 3000
    data_dir: Path = Field(default_factory=data_dir_default)
    log_level: str = "info"
    language: Literal["id", "en"] = "id"
    graphics_profile: Literal["performance", "balanced", "quality"] = "balanced"
    active_project_id: str | None = None

    # Defaults for orchestration policy
    qa_max_fix_cycles: int = 3
    run_lease_seconds: float = 900.0
    workflow_timeout_seconds: float = 1800.0
    provider_timeout_seconds: float = 60.0
    managed_9router: bool = False
    router9_port: int = 20128
    router9_url: str = "http://127.0.0.1:20128/v1"
    router9_version: str = ""
    router9_artifact_url: str = ""
    router9_artifact_sha256: str = ""
    router9_entrypoint: str = ""
    router9_autostart: bool = False
    router9_startup_timeout: float = 15.0
    direct_fallback_enabled: bool = False
    provider_retry_attempts: int = 2
    provider_retry_backoff_seconds: float = 0.1
    sandbox_mode: Literal["auto", "required", "off"] = "auto"

    @field_validator("host")
    @classmethod
    def _loopback_only(cls, v: str) -> str:
        # Local-first: bind loopback only unless explicitly overridden
        allowed = {"127.0.0.1", "localhost", "::1"}
        if v not in allowed:
            raise ValueError(
                "DOVIA hanya boleh bind ke loopback (127.0.0.1/localhost/::1) "
                "kecuali diizinkan lewat ADR keamanan."
            )
        return v

    @property
    def db_path(self) -> Path:
        return self.data_dir / "dovia.db"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def artifacts_dir(self) -> Path:
        return self.data_dir / "artifacts"

    @property
    def secrets_path(self) -> Path:
        return self.data_dir / "secrets.json"

    @property
    def frontend_dir(self) -> Path:
        # bundled frontend lives inside the package
        return Path(__file__).parent / "frontend"

    def ensure_dirs(self) -> None:
        for p in (self.data_dir, self.log_dir, self.artifacts_dir):
            p.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


_runtime_settings: Settings | None = None


def set_runtime_settings(settings: Settings | None) -> None:
    """Make the settings owned by the running app visible to module-level helpers.

    ``create_app(settings)`` accepts an explicit Settings instance (tests, embedded
    runs). Helpers such as services/orchestrator/agents historically called the
    process-wide cached get_settings(); binding the active app settings here keeps
    those helpers aligned with the app actually serving requests.
    """
    global _runtime_settings
    _runtime_settings = settings


def resolve_settings() -> Settings:
    """Active app settings when an app is running, otherwise the cached env settings.

    If the environment settings were rebuilt (same data dir but updated options),
    prefer them so runtime env overrides are not shadowed by an old app snapshot.
    """
    env_settings = get_settings()
    if _runtime_settings is not None and _runtime_settings.data_dir != env_settings.data_dir:
        return _runtime_settings
    return env_settings


def new_token() -> str:
    return secrets.token_urlsafe(32)
