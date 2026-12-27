"""Secret storage abstraction (PRD §18.6, DOV-037).

Secrets are stored outside the SQLite DB and config, in a 0600 JSON file inside
the DOVIA data dir. If `keyring` is installed it is preferred.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

try:  # optional OS keychain
    import keyring  # type: ignore
except Exception:  # pragma: no cover
    keyring = None

SERVICE = "dovia"


class SecretStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass

    def _load(self) -> dict[str, str]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self, data: dict[str, str]) -> None:
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def set(self, ref: str, value: str) -> None:  # noqa: A003
        if keyring is not None:  # pragma: no cover
            try:
                keyring.set_password(SERVICE, ref, value)
                return
            except Exception:
                pass
        data = self._load()
        data[ref] = value
        self._save(data)

    def get(self, ref: str) -> str | None:
        if keyring is not None:  # pragma: no cover
            try:
                v = keyring.get_password(SERVICE, ref)
                if v:
                    return v
            except Exception:
                pass
        return self._load().get(ref)

    def delete(self, ref: str) -> None:
        if keyring is not None:  # pragma: no cover
            try:
                keyring.delete_password(SERVICE, ref)
            except Exception:
                pass
        data = self._load()
        if ref in data:
            del data[ref]
            self._save(data)

    def mask(self, ref: str) -> str | None:
        v = self.get(ref)
        if not v:
            return None
        if len(v) <= 4:
            return "****"
        return "****" + v[-4:]
