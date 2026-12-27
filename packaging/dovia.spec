# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for a self-contained console binary of DOVIA.
# Build: pyinstaller packaging/dovia.spec --noconfirm --distpath dist/native --workpath build/pyinstaller
import os
from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

hiddenimports = []
for pkg in [
    "uvicorn", "uvicorn.logging", "uvicorn.loops.auto", "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto", "uvicorn.lifespan.on", "websockets",
    "langgraph", "langgraph.checkpoint.sqlite", "langgraph.checkpoint.sqlite.aio",
    "alembic", "alembic.runtime.migration", "sqlalchemy.dialects.sqlite", "aiosqlite",
]:
    try:
        hiddenimports += collect_submodules(pkg)
    except Exception:
        pass
hiddenimports = sorted(set(hiddenimports))

a = Analysis(
    [os.path.join(ROOT, "packaging", "pyinstaller_entry.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (os.path.join(ROOT, "dovia", "frontend"), "dovia/frontend"),
        (os.path.join(ROOT, "dovia", "migrations"), "dovia/migrations"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["playwright", "pytest", "ruff", "PIL"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="dovia",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=os.path.join(ROOT, "packaging", "dovia.ico"),
)
