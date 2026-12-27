"""Browser E2E tests with Playwright + Chromium (DOV-060, DOV-100).

Runs against a real uvicorn server on a loopback port with an isolated data dir.
Skipped automatically when Playwright/Chromium is unavailable.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
CHROME_CANDIDATES = [
    os.environ.get("DOVIA_TEST_CHROME", ""),
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
]


def _chrome_path() -> str | None:
    for c in CHROME_CANDIDATES:
        if c and Path(c).is_file():
            return c
    return None


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("browser-data")
    port = _free_port()
    env = {**os.environ, "DOVIA_DATA_DIR": str(data_dir), "DOVIA_LOG_LEVEL": "warning"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "dovia.api:create_app", "--factory",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 25
    healthy = False
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        try:
            if httpx.get(f"{base}/api/health", timeout=0.5).status_code == 200:
                healthy = True
                break
        except Exception:
            pass
        time.sleep(0.15)
    if not healthy:
        out = proc.stdout.read() if proc.stdout else ""
        proc.terminate()
        pytest.fail(f"live server tidak siap: {out[-1500:]}")
    yield base
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


@pytest.fixture(scope="module")
def browser():
    with playwright_sync.sync_playwright() as p:
        exe = _chrome_path()
        kwargs = {"headless": True, "args": [
            "--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle",
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        ]}
        if exe:
            kwargs["executable_path"] = exe
        try:
            b = p.chromium.launch(**kwargs)
        except Exception as exc:  # pragma: no cover - environment dependent
            pytest.skip(f"Chromium tidak dapat dijalankan: {exc}")
        yield b
        b.close()


def _collect_errors(page):
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None)
    page.on("response", lambda r: errors.append(f"http {r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: errors.append(f"failed {r.url}"))
    return errors


def _wait_ready(page):
    page.wait_for_function(
        "() => { const el = document.getElementById('metric-active'); const t = document.getElementById('runtime-label');"
        " return el && el.textContent.trim() !== '—' && t && !t.textContent.includes('memeriksa'); }",
        timeout=15000,
    )


def _wait_modal_open(page, modal_id):
    page.wait_for_function(
        f"() => {{ const m = document.getElementById('{modal_id}'); return m && !m.classList.contains('hidden'); }}",
        timeout=20000,
    )


def test_desktop_full_flow_and_all_views(browser, live_server, tmp_path):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = _collect_errors(page)
    page.goto(live_server, wait_until="domcontentloaded")
    _wait_ready(page)

    # Dashboard rendered with seeded project and live runtime info
    assert "Sample Project" in page.inner_text("#sidebar-project-name")
    assert page.inner_text("#header-status-text").startswith("Status: ")
    assert page.inner_text("#metric-active").strip().isdigit()
    assert page.locator("#agent-strip [data-agent]").count() == 3
    assert page.locator("#workflow-table-body tr").count() >= 1

    # --- New task via UI -> PM plan -> review modal -> Escape closes -> reopen -> Approve ---
    prompt = f"Browser E2E tambah fitur profil {int(time.time())}"
    page.click("#new-task-button")
    _wait_modal_open(page, "new-task-modal")
    page.fill("#new-task-prompt", prompt)
    page.click("#new-task-submit")
    _wait_modal_open(page, "review-modal")
    assert "Proposed tasks" in page.inner_text("#review-body")
    assert page.locator("#review-body .rounded-lg.border").count() >= 1
    page.screenshot(path=str(tmp_path / "review_modal.png"))

    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('review-modal').classList.contains('hidden')", timeout=5000)
    # Pending approval banner / metric reflects need approval; reopen from dashboard card
    page.wait_for_function("() => Number(document.getElementById('metric-approval').textContent) >= 1", timeout=10000)
    page.click("#review-plan-card")
    _wait_modal_open(page, "review-modal")
    page.click("#approve-plan")
    page.wait_for_function(
        "() => [...document.querySelectorAll('#toast-region *')].some(e => e.textContent.includes('Rencana disetujui'))",
        timeout=15000,
    )
    page.wait_for_function("() => document.getElementById('review-modal').classList.contains('hidden')", timeout=5000)

    # Backend confirmation: workflow must actually complete (not just optimistic UI)
    deadline = time.time() + 40
    final = None
    while time.time() < deadline:
        wfs = httpx.get(f"{live_server}/api/workflows", timeout=5).json()
        final = next((w for w in wfs if w["prompt"] == prompt), None)
        if final and final["status"] in ("completed", "blocked", "failed", "cancelled"):
            break
        time.sleep(0.3)
    assert final is not None and final["status"] == "completed", final
    assert final["qa_reports"] and final["qa_reports"][-1]["verdict"] == "pass"
    assert final["progress"] == 100

    # Reload: persisted workflow visible on dashboard (hash route direct refresh)
    page.reload(wait_until="domcontentloaded")
    _wait_ready(page)
    assert prompt[:25] in page.inner_text("#workflow-table-body")
    assert page.locator("#workflow-table-body tr").count() >= 1

    # Dashboard keeps a lightweight 2D office overview; 3D office and old menus are gone.
    assert page.locator("script[src='/vendor/three.min.js']").count() == 0
    assert page.locator(".nav-link[data-page='Virtual Office']").count() == 0
    assert page.locator(".nav-link").count() == 6
    assert "Office Overview" in page.inner_text("section.view.active[data-view='Dashboard']")
    assert page.locator("#office-3d-container, #view-virtual-office").count() == 0
    page.screenshot(path=str(tmp_path / "dashboard_2d.png"))

    # --- Workflows page: Runs / Task Board / QA / Activity tabs inside one menu ---
    page.click('.nav-link[data-page="Workflows"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Workflows'")
    assert page.locator("section.view.active[data-view='Workflows']").count() == 1
    assert page.locator("[data-workflow-tab]").count() == 4
    page.wait_for_selector("#workflows-panel article")
    assert prompt[:25] in page.inner_text("#workflows-panel")
    assert page.get_attribute("#workflow-tab-runs", "aria-selected") == "true"

    page.click('[data-workflow-tab="board"]')
    page.wait_for_function(
        "() => location.hash.endsWith('/board') && document.querySelectorAll('#workflows-panel .kanban-col').length === 5"
    )
    assert page.get_attribute("#workflow-tab-board", "aria-selected") == "true"
    assert page.locator("#workflows-panel .kanban-col article").count() >= 1
    page.screenshot(path=str(tmp_path / "workflows_board.png"))

    page.click('[data-workflow-tab="qa"]')
    page.wait_for_function(
        "() => location.hash.endsWith('/qa') && document.getElementById('workflows-panel').textContent.includes('PASS')"
    )
    assert page.get_attribute("#workflow-tab-qa", "aria-selected") == "true"
    assert page.locator("#workflows-panel article").count() >= 1

    page.click('[data-workflow-tab="activity"]')
    page.wait_for_function(
        "() => location.hash.endsWith('/activity') && document.querySelectorAll('#workflows-panel .activity-item').length > 0"
    )
    assert page.get_attribute("#workflow-tab-activity", "aria-selected") == "true"

    # --- Every sidebar page renders without errors ---
    pages = ["Projects", "Workflows", "AI Agents", "Code Workspace", "AI Providers & Models"]
    for name in pages:
        page.click(f'.nav-link[data-page="{name}"]')
        page.wait_for_function(
            "n => document.getElementById('page-title').textContent.trim() === n", arg=name, timeout=5000
        )
        assert page.locator(f"section.view.active[data-view='{name}']").count() == 1
        # No "Gagal merender halaman" toast
        assert "Gagal merender" not in page.inner_text("#toast-region")
        # Each view has meaningful content
        assert len(page.inner_text(f"section.view.active[data-view='{name}']").strip()) > 40

    # AI Agents: no raw tool_permissions JSON editor; provider presets stay focused.
    page.click('.nav-link[data-page="AI Agents"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'AI Agents'")
    assert page.locator("#view-agents .agent-config-form").count() == 3
    assert page.locator("#view-agents textarea[name='tool_permissions']").count() == 0
    page.click('.nav-link[data-page="AI Providers & Models"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'AI Providers & Models'")
    preset_options = page.locator("#provider-preset option").all_inner_texts()
    assert not any("NusaGate" in o or "Tokenku" in o for o in preset_options)

    # Canonical deep link keeps Workflows/QA tab active on refresh.
    page.goto(f"{live_server}/#/Workflows/qa", wait_until="domcontentloaded")
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Workflows'", timeout=10000)
    assert page.locator("section.view.active[data-view='Workflows']").count() == 1
    page.wait_for_function("() => document.getElementById('workflow-tab-qa')?.getAttribute('aria-selected') === 'true'")
    page.screenshot(path=str(tmp_path / "qa_page.png"))

    # Legacy bookmarks map onto the merged Workflows page.
    page.goto(f"{live_server}/#/QA%20%26%20Testing", wait_until="domcontentloaded")
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Workflows'", timeout=10000)
    page.wait_for_function("() => document.getElementById('workflow-tab-qa')?.getAttribute('aria-selected') === 'true'")

    relevant = [e for e in errors if "favicon" not in e.lower()]
    # Headless software WebGL can emit benign GPU warnings; anything else fails
    relevant = [e for e in relevant if "webgl" not in e.lower() and "gpu" not in e.lower()]
    assert relevant == [], relevant
    ctx.close()


def test_project_folder_picker(browser, live_server, tmp_path):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = _collect_errors(page)
    page.goto(live_server, wait_until="domcontentloaded")
    _wait_ready(page)

    page.click('.nav-link[data-page="Projects"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Projects'")

    parent = tmp_path / "picker-parent"
    project_dir = parent / "my-project"
    project_dir.mkdir(parents=True)
    (parent / "sub-a").mkdir()
    (parent / ".secret-folder").mkdir()
    (parent / "notes.txt").write_text("x", encoding="utf-8")
    # Git repo with an initial commit; package.json is a new change for checkpoint test.
    subprocess.run(["git", "init", "-q"], cwd=project_dir, check=True)
    subprocess.run(["git", "config", "user.email", "dovia@test.local"], cwd=project_dir, check=True)
    subprocess.run(["git", "config", "user.name", "DOVIA Test"], cwd=project_dir, check=True)
    (project_dir / "app.js").write_text("export const app = true;\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.js"], cwd=project_dir, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=project_dir, check=True)
    (project_dir / "package.json").write_text(json.dumps({
        "scripts": {"test": "vitest run", "build": "vite build"},
        "dependencies": {"react": "^18", "react-dom": "^18"},
        "devDependencies": {"vite": "^5"},
    }), encoding="utf-8")

    page.fill("#project-workspace-path", str(parent))
    page.click("#project-browse")
    _wait_modal_open(page, "folder-picker-modal")
    parent_resolved = str(parent.resolve())
    page.wait_for_function(
        "p => document.getElementById('folder-picker-current').textContent.trim() === p"
        " && !document.getElementById('folder-picker-select').disabled",
        arg=parent_resolved,
    )
    assert page.locator("#folder-picker-list [data-folder-path]").count() == 2
    list_text = page.inner_text("#folder-picker-list")
    assert "my-project" in list_text and "sub-a" in list_text
    assert ".secret-folder" not in list_text and "notes.txt" not in list_text
    assert page.is_enabled("#folder-picker-select")

    page.locator("#folder-picker-list [data-folder-path]").filter(has_text="my-project").click()
    project_resolved = str(project_dir.resolve())
    page.wait_for_function(
        "p => document.getElementById('folder-picker-current').textContent.trim() === p"
        " && !document.getElementById('folder-picker-select').disabled",
        arg=project_resolved,
    )
    assert "my-project" in page.inner_text("#folder-picker-breadcrumb")
    page.screenshot(path=str(tmp_path / "folder_picker.png"))

    # Naik lalu masuk lagi, lalu pilih folder.
    page.click("#folder-picker-up")
    page.wait_for_function(
        "p => document.getElementById('folder-picker-current').textContent.trim() === p"
        " && !document.getElementById('folder-picker-select').disabled",
        arg=parent_resolved,
    )
    page.locator("#folder-picker-list [data-folder-path]").filter(has_text="my-project").click()
    page.wait_for_function(
        "p => document.getElementById('folder-picker-current').textContent.trim() === p"
        " && !document.getElementById('folder-picker-select').disabled",
        arg=project_resolved,
    )
    page.click("#folder-picker-select")
    page.wait_for_function("() => document.getElementById('folder-picker-modal').classList.contains('hidden')")
    assert page.input_value("#project-workspace-path") == project_resolved
    assert page.input_value("#project-form input[name='name']") == "my-project"

    # Folder picker otomatis mendeteksi stack + saran command dan mengisi field yang kosong.
    page.wait_for_function(
        "() => { const b = document.getElementById('project-detection');"
        " return b && !b.classList.contains('hidden') && b.textContent.includes('React + Vite'); }",
        timeout=10000,
    )
    assert page.input_value("#project-stack") == "React + Vite"
    commands_value = page.input_value("#project-form textarea[name='allowed_commands']")
    assert "npm test" in commands_value and "npm run build" in commands_value
    assert "Web" in page.inner_text("#project-detection")
    page.screenshot(path=str(tmp_path / "projects_detected.png"))

    # Escape menutup modal tanpa mengubah input.
    page.click("#project-browse")
    _wait_modal_open(page, "folder-picker-modal")
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('folder-picker-modal').classList.contains('hidden')")
    assert page.input_value("#project-workspace-path") == project_resolved

    # Simpan project memakai path hasil folder picker.
    page.click("#project-submit")
    deadline = time.time() + 15
    created = None
    while time.time() < deadline:
        projects = httpx.get(f"{live_server}/api/projects", timeout=5).json()
        created = next((p for p in projects if p["workspace_path"] == project_resolved), None)
        if created:
            break
        time.sleep(0.25)
    assert created is not None and created["name"] == "my-project"
    assert created["stack"] == "React + Vite"
    assert "npm test" in created["allowed_commands"]
    page.wait_for_function("() => document.getElementById('view-projects').textContent.includes('my-project')")
    page.select_option("#project-preset", "mobile-flutter")
    assert page.input_value("#project-stack") == "Flutter / Dart"
    assert "flutter test" in page.input_value("#project-form textarea[name='allowed_commands']")

    # Git checkpoint commit opt-in dari UI di Code Workspace.
    page.click('.nav-link[data-page="Code Workspace"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Code Workspace'")
    page.wait_for_selector("#git-commit-form")
    message = "chore: test project checkpoint"
    page.fill("#git-commit-message", message)
    page.click("#git-commit-submit")
    page.wait_for_function(
        "() => document.getElementById('git-status')?.textContent.includes('Working tree bersih')",
        timeout=10000,
    )
    log = subprocess.run(
        ["git", "log", "-1", "--pretty=%s"], cwd=project_dir, capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert log == message

    assert errors == [], errors
    ctx.close()


def test_mobile_navigation_and_modal(browser, live_server, tmp_path):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = _collect_errors(page)
    page.goto(live_server, wait_until="domcontentloaded")
    _wait_ready(page)

    # Sidebar starts off-canvas on mobile
    assert "-translate-x-full" in page.get_attribute("#sidebar", "class")
    page.click("#open-sidebar")
    page.wait_for_function("() => !document.getElementById('sidebar').classList.contains('-translate-x-full')")
    assert "hidden" not in page.get_attribute("#sidebar-overlay", "class").split()
    page.click('.nav-link[data-page="Projects"]')
    page.wait_for_function("() => document.getElementById('page-title').textContent.trim() === 'Projects'")
    page.wait_for_function("() => document.getElementById('sidebar').classList.contains('-translate-x-full')")
    assert "hidden" in page.get_attribute("#sidebar-overlay", "class").split()

    # Folder picker fits mobile viewport and closes via Escape
    page.click("#project-browse")
    _wait_modal_open(page, "folder-picker-modal")
    picker_box = page.locator("#folder-picker-modal > div").bounding_box()
    assert picker_box and picker_box["width"] <= 390
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('folder-picker-modal').classList.contains('hidden')", timeout=5000)

    # New task modal fits viewport and closes via backdrop / Escape
    page.click("#new-task-button")
    _wait_modal_open(page, "new-task-modal")
    modal_box = page.locator("#new-task-modal > div").bounding_box()
    assert modal_box and modal_box["width"] <= 390
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('new-task-modal').classList.contains('hidden')", timeout=5000)

    # No horizontal scroll on mobile
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 2, f"horizontal overflow {overflow}px"
    page.screenshot(path=str(tmp_path / "mobile_dashboard.png"))
    assert errors == [], errors
    ctx.close()
