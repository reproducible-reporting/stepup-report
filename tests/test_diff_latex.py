# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.diff_latex."""

import shlex
import subprocess

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.diff_latex import DEFAULT_LATEXDIFF_ARGS, main


def write_inputs(*paths: Path):
    """Write empty sources, which the fake latexdiff never reads."""
    for path in paths:
        path.parent.makedirs_p()
        path.write_text("", encoding="utf-8")


@pytest.fixture
def commands(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replace latexdiff by a function that records its arguments."""
    commands = []

    def fake_run_subprocess(command: str) -> subprocess.CompletedProcess:
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, stdout="\\DIFadd{new}\n", stderr="")

    monkeypatch.setattr("stepup.report.diff_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_LATEXDIFF", raising=False)
    monkeypatch.delenv("STEPUP_REPORT_LATEXDIFF_ARGS", raising=False)
    return commands


def test_main_default(commands: list[list[str]], path_tmp: Path):
    """When the destination is a directory, the output has the name of the new source."""
    write_inputs(path_tmp / "old/paper.tex", path_tmp / "new/paper.tex")
    main([path_tmp / "old/paper.tex", path_tmp / "new/paper.tex", f"{path_tmp}/"])
    assert commands == [
        [
            "latexdiff",
            *DEFAULT_LATEXDIFF_ARGS,
            path_tmp / "old/paper.tex",
            path_tmp / "new/paper.tex",
            "--no-label",
        ]
    ]
    with open(path_tmp / "paper.tex", encoding="utf-8", newline="") as fh:
        assert fh.read() == "\\DIFadd{new}\n"


def test_main_env_vars(commands: list[list[str]], monkeypatch, path_tmp: Path):
    monkeypatch.setenv("STEPUP_REPORT_LATEXDIFF", "my latexdiff")
    monkeypatch.setenv("STEPUP_REPORT_LATEXDIFF_ARGS", "--type=CFONT '--exclude-textcmd=a b'")
    write_inputs(path_tmp / "old.bbl", path_tmp / "new.bbl")
    main([path_tmp / "old.bbl", path_tmp / "new.bbl", path_tmp / "diff.bbl"])
    assert commands[0][:3] == ["my latexdiff", "--type=CFONT", "--exclude-textcmd=a b"]


def test_main_options(commands: list[list[str]], monkeypatch, path_tmp: Path):
    monkeypatch.setenv("STEPUP_REPORT_LATEXDIFF", "ignored")
    monkeypatch.setenv("STEPUP_REPORT_LATEXDIFF_ARGS", "--ignored")
    write_inputs(path_tmp / "old.tex", path_tmp / "new.tex")
    argv = [path_tmp / "old.tex", path_tmp / "new.tex", path_tmp / "diff.tex", "--latexdiff=ld"]
    main([*argv, "--latexdiff-args=--type=CFONT"])
    main([*argv, "--latexdiff-args="])
    assert commands[0][:2] == ["ld", "--type=CFONT"]
    assert commands[1][:2] == ["ld", path_tmp / "old.tex"]


def test_main_env_args_unbalanced_quote(
    commands: list[list[str]], monkeypatch, capsys, path_tmp: Path
):
    monkeypatch.setenv("STEPUP_REPORT_LATEXDIFF_ARGS", "--type='CFONT")
    write_inputs(path_tmp / "old.tex", path_tmp / "new.tex")
    with raises_reported_error(
        capsys, "sr-diff-latex", "Cannot split STEPUP_REPORT_LATEXDIFF_ARGS"
    ):
        main([path_tmp / "old.tex", path_tmp / "new.tex", path_tmp / "diff.tex"])
    assert commands == []
