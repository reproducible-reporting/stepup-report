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
