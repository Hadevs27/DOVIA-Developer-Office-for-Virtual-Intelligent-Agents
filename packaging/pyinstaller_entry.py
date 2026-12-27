"""Frozen entrypoint for PyInstaller builds (console)."""
from dovia import api as _api  # noqa: F401  (ensure FastAPI app modules are frozen)
from dovia.cli import app

if __name__ == "__main__":
    app()
