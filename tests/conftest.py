# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Pytest configuration."""

import contextlib
import importlib
import re
import subprocess
from collections.abc import Iterator

import pytest

import stepup.core.api

# As a plugin, `stepup.core.pytest` also gets its assertions rewritten.
pytest_plugins = ("stepup.core.pytest",)


@pytest.fixture(autouse=True)
def _unset_stepup_debug(monkeypatch: pytest.MonkeyPatch):
    """Pin `STEPUP_DEBUG` off, because unit tests inherit the developer's environment.

    With `STEPUP_DEBUG` set, a console script raises its expected errors again
    instead of printing them as a message, and `.envrc` sets it.
    The examples are unaffected, because `run_example` sets it in the child environment.
    """
    monkeypatch.delenv("STEPUP_DEBUG", raising=False)


@pytest.fixture(autouse=True)
def _fresh_amend_history(monkeypatch: pytest.MonkeyPatch):
    """Start every test with an empty history of `amend()` calls.

    In a step, a console script runs in a new process, whose history starts empty.
    The tests call it in one process, in which the history would otherwise accumulate,
    so that `get_amended_info()` would also return the paths amended by earlier tests.
    """
    monkeypatch.setattr(stepup.core.api, "_AMEND_HISTORY", stepup.core.api.AmendTracker())


def has_weasyprint_libraries() -> bool:
    """Check that WeasyPrint can load the libraries of Pango and GLib, which it does on import."""
    try:
        importlib.import_module("weasyprint")
    except OSError:
        return False
    return True


def run_tool(*args: str):
    """Run one of the StepUp Report command-line tools in a subprocess, as StepUp does."""
    subprocess.run(args, stdin=subprocess.DEVNULL, check=True)


@contextlib.contextmanager
def raises_reported_error(capsys: pytest.CaptureFixture, prog: str, match: str) -> Iterator[None]:
    """Check that a console script reports an expected error as a message and exits with `1`.

    Parameters
    ----------
    capsys
        The fixture that captures standard error.
    prog
        The name of the console script.
    match
        A regular expression that the message must match, as with `pytest.raises()`.
    """
    with pytest.raises(SystemExit) as exc_info:
        yield
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    # The script may write other output to standard error before the message.
    prefix = re.search(f"^{re.escape(prog)}: error: ", err, re.MULTILINE)
    assert prefix is not None
    assert re.search(match, err[prefix.end() :]) is not None


def record_amended_env(monkeypatch: pytest.MonkeyPatch, module: str) -> list[str]:
    """Replace `amend()` in a module with a fake that records the amended variables.

    Parameters
    ----------
    monkeypatch
        The fixture that replaces `amend()`.
    module
        The dotted name of the module, e.g. `stepup.report.compile_typst`.

    Returns
    -------
    amended_env
        The list to which the variables of every call are appended.
    """
    amended_env = []

    def fake_amend(*, env=(), **kwargs):
        amended_env.extend(env)

    monkeypatch.setattr(f"{module}.amend", fake_amend)
    return amended_env
