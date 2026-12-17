"""Check that mypy (static Python type checker) is on PATH."""

from __future__ import annotations

import shutil
import subprocess

from win_dev_doctor.models import BaseCheck, CheckResult, Status

_VERSION_TIMEOUT = 10


def _mypy_version(path: str) -> str | None:
    try:
        proc = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=_VERSION_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    output = (proc.stdout or proc.stderr).strip()
    return output.splitlines()[0] if output else None


class MypyCheck(BaseCheck):
    id = "mypy"
    name = "mypy"
    category = "toolchain"
    description = "Check whether mypy is on PATH and report its version."
    order = 65

    def run(self) -> CheckResult:
        path = shutil.which("mypy")
        if not path:
            return CheckResult(
                check_id=self.id,
                name=self.name,
                category=self.category,
                status=Status.INFO,
                summary="mypy is not installed or not on PATH (skipped)",
                fix_hint=(
                    "Install it with `uv tool install mypy` or `pipx install mypy` "
                    "if you type-check Python."
                ),
            )

        version = _mypy_version(path)
        if version is None:
            return CheckResult(
                check_id=self.id,
                name=self.name,
                category=self.category,
                status=Status.WARN,
                summary="mypy is on PATH but `mypy --version` could not be read",
                fix_hint=(
                    "Run `mypy --version` in a terminal to inspect the error or reinstall with "
                    "`uv tool install --force mypy`."
                ),
            )

        return CheckResult(
            check_id=self.id,
            name=self.name,
            category=self.category,
            status=Status.OK,
            summary=f"mypy is installed ({version})",
        )
