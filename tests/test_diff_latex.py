# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.diff_latex."""

import re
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
def stdout() -> list[bytes]:
    """The output of the fake latexdiff, which a test may replace."""
    return [b"\\DIFadd{new}\n"]


@pytest.fixture
def commands(monkeypatch: pytest.MonkeyPatch, stdout: list[bytes]) -> list[list[str]]:
    """Replace latexdiff by a function that records its arguments."""
    commands = []

    def fake_run_subprocess(
        command: str, *, text: bool | None = None
    ) -> subprocess.CompletedProcess:
        assert text is False
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, stdout=stdout[0], stderr=b"")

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
            "--encoding=utf8",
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


def test_main_input_not_utf8(commands: list[list[str]], capsys, path_tmp: Path):
    write_inputs(path_tmp / "new.tex")
    (path_tmp / "old.tex").write_bytes(b"\\documentclass{article}\nCaf\xe9\n")
    with raises_reported_error(
        capsys,
        "sr-diff-latex",
        re.escape(
            f"The file '{path_tmp / 'old.tex'}' is not valid UTF-8: "
            "the byte 0xe9 on line 2, column 4 cannot be decoded."
        ),
    ):
        main([path_tmp / "old.tex", path_tmp / "new.tex", path_tmp / "diff.tex"])
    assert commands == []


def test_main_output_utf8(commands: list[list[str]], stdout: list[bytes], path_tmp: Path):
    r"""Characters that are not ASCII are kept, and line endings are translated to `\n`."""
    stdout[0] = "Caf\u00e9 \\DIFadd{\u5927\u962a}\r\nend\r\n".encode()
    write_inputs(path_tmp / "old.tex", path_tmp / "new.tex")
    main([path_tmp / "old.tex", path_tmp / "new.tex", path_tmp / "diff.tex"])
    with open(path_tmp / "diff.tex", encoding="utf-8", newline="") as fh:
        assert fh.read() == "Caf\u00e9 \\DIFadd{\u5927\u962a}\nend\n"


def test_main_output_not_utf8(
    commands: list[list[str]], stdout: list[bytes], capsys, path_tmp: Path
):
    stdout[0] = b"Caf\xe9 \\DIFadd{new}\n"
    write_inputs(path_tmp / "old.tex", path_tmp / "new.tex")
    with raises_reported_error(
        capsys, "sr-diff-latex", "The output of latexdiff is not valid UTF-8"
    ):
        main([path_tmp / "old.tex", path_tmp / "new.tex", path_tmp / "diff.tex"])
    assert not (path_tmp / "diff.tex").exists()
