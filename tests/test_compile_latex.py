# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_latex."""

import shlex
import subprocess

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.compile_latex import main


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], ["-shell-escape", "-halt-on-error"]),
        (["--latex-args="], []),
        (["--latex-args=-synctex=1"], ["-synctex=1"]),
    ],
)
def test_main_latex_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted `--latex-args` falls back to the variable, while an empty one adds nothing."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(shlex.split(command))
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", "-shell-escape -halt-on-error")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    main([path_tex, *option])
    # The aux file converges after the second run.
    expected = ["pdflatex", "-recorder", "-interaction=errorstopmode", *extra, "doc"]
    assert commands == [expected, expected]


def test_main_failure_without_log(monkeypatch, capsys, path_tmp: Path):
    """The output of LaTeX is shown when it fails before it writes its log file."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "Unknown option.\n")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = (
        f"^pdflatex failed with exit status 1 without writing the log file {path_tmp}/doc.log."
    )
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.parametrize(
    ("env", "option", "nrun"),
    [
        (None, [], 5),
        ("3", [], 3),
        ("3", ["--maxrep=2"], 2),
    ],
)
def test_main_maxrep(monkeypatch, path_tmp: Path, env: str | None, option: list[str], nrun: int):
    """An omitted `--maxrep` falls back to the variable, or to 5 when it is not set."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        # The aux file changes in every run, so it never converges.
        for ext in "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        (Path(workdir) / "doc.aux").write_text(f"{len(commands)}\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    if env is None:
        monkeypatch.delenv("STEPUP_REPORT_LATEX_MAXREP", raising=False)
    else:
        monkeypatch.setenv("STEPUP_REPORT_LATEX_MAXREP", env)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        main([path_tex, *option])
    assert exc_info.value.code == 1
    assert len(commands) == nrun


@pytest.mark.parametrize("value", ["0", "-5", "many"])
def test_main_invalid_env_maxrep(monkeypatch, capsys, path_tmp: Path, value: str):
    def fake_run_subprocess(command: str, workdir: str, check: bool):
        raise AssertionError("LaTeX must not run with an invalid variable.")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX_MAXREP", value)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with raises_reported_error(
        capsys, "sr-compile-latex", "^Invalid value of STEPUP_REPORT_LATEX_MAXREP: "
    ):
        main([path_tex])
