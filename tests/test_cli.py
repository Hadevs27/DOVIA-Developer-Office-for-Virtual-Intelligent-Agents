"""CLI tests (DOV-029)."""
from typer.testing import CliRunner

from dovia.cli import app

runner = CliRunner()


def test_version():
    res = runner.invoke(app, ["version"])
    assert res.exit_code == 0
    assert "0.1.0" in res.stdout


def test_config_masks_secrets():
    res = runner.invoke(app, ["config"])
    assert res.exit_code == 0
    assert "api_key" not in res.stdout.lower()
    assert "host" in res.stdout


def test_stop_without_pid(isolated_env):
    res = runner.invoke(app, ["stop"])
    assert res.exit_code == 1
    assert "tidak" in res.stdout.lower()


def test_doctor(isolated_env, tmp_path):
    res = runner.invoke(app, ["doctor"])
    # May return 1 if DB not created yet in this fresh env; checks must run
    assert "Python" in res.stdout
    assert "Data directory" in res.stdout
