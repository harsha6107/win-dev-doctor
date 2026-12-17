"""Tests for the mypy check."""

from __future__ import annotations

import subprocess

from win_dev_doctor.checks import mypy_tool
from win_dev_doctor.models import Status, check_tags

VERSION = "mypy 1.13.0 (compiled: yes)"
MYPY_PATH = "C:/tools/mypy.exe"


def test_missing_mypy_is_information(monkeypatch) -> None:
    monkeypatch.setattr(mypy_tool.shutil, "which", lambda binary: None)

    result = mypy_tool.MypyCheck().run()

    assert result.status is Status.INFO
    assert "not installed" in result.summary
    assert result.fix_hint and "mypy" in result.fix_hint


def test_installed_mypy_reports_version(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(mypy_tool.shutil, "which", lambda binary: MYPY_PATH)
    monkeypatch.setattr(mypy_tool, "_mypy_version", lambda path: calls.append(path) or VERSION)

    result = mypy_tool.MypyCheck().run()

    assert result.status is Status.OK
    assert VERSION in result.summary
    assert calls == [MYPY_PATH]


def test_unreadable_version_warns(monkeypatch) -> None:
    monkeypatch.setattr(mypy_tool.shutil, "which", lambda binary: MYPY_PATH)
    monkeypatch.setattr(mypy_tool, "_mypy_version", lambda path: None)

    result = mypy_tool.MypyCheck().run()

    assert result.status is Status.WARN
    assert "could not be read" in result.summary


def test_version_reads_first_output_line(monkeypatch) -> None:
    calls = []

    class Proc:
        returncode = 0
        stdout = f"{VERSION}\n"
        stderr = ""

    def run(*args, **kwargs):
        calls.append((args[0], kwargs["timeout"]))
        return Proc()

    monkeypatch.setattr(mypy_tool.subprocess, "run", run)

    assert mypy_tool._mypy_version(MYPY_PATH) == VERSION
    assert calls == [([MYPY_PATH, "--version"], mypy_tool._VERSION_TIMEOUT)]


def test_version_is_none_on_nonzero_exit(monkeypatch) -> None:
    class Proc:
        returncode = 1
        stdout = ""
        stderr = "error"

    monkeypatch.setattr(mypy_tool.subprocess, "run", lambda *args, **kwargs: Proc())

    assert mypy_tool._mypy_version(MYPY_PATH) is None


def test_version_is_none_when_mypy_cannot_start(monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise OSError("not found")

    monkeypatch.setattr(mypy_tool.subprocess, "run", fail)

    assert mypy_tool._mypy_version(MYPY_PATH) is None


def test_version_is_none_on_timeout(monkeypatch) -> None:
    def hang(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="mypy", timeout=mypy_tool._VERSION_TIMEOUT)

    monkeypatch.setattr(mypy_tool.subprocess, "run", hang)

    assert mypy_tool._mypy_version(MYPY_PATH) is None


def test_check_is_discovered_and_tagged_python() -> None:
    from win_dev_doctor.registry import discover_checks

    checks = {check.id: check for check in discover_checks()}
    assert "mypy" in checks
    assert "python" in check_tags(checks["mypy"])
