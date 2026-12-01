# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_tectonic."""

import subprocess

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.compile_tectonic import main, parse_makefile_rules


@pytest.mark.parametrize(
    ("text", "out_paths", "inp_paths"),
    [
        (
            "paper.pdf : paper.tex \\\n  generated.tex \\\n  smile.pdf\n",
            ["paper.pdf"],
            ["paper.tex", "generated.tex", "smile.pdf"],
        ),
        ("../out\\paper.pdf : paper.tex\n", ["../out\\paper.pdf"], ["paper.tex"]),
        (
            "C:\\work\\out\\paper.pdf : paper.tex \\\n  C:\\work\\out\\smile.pdf\n",
            ["C:\\work\\out\\paper.pdf"],
            ["paper.tex", "C:\\work\\out\\smile.pdf"],
        ),
        (": paper.tex\n", [], ["paper.tex"]),
    ],
)
def test_parse_makefile_rules(text: str, out_paths: list[str], inp_paths: list[str]):
    assert parse_makefile_rules(text) == (out_paths, inp_paths)


def test_main_failure(monkeypatch, capsys, path_tmp: Path):
    """A failing Tectonic is reported with its exit status."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 3, "", "error: something bad happened\n")

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_ARGS", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    message = r"^tectonic failed with exit status 3\.$"
    with raises_reported_error(capsys, "sr-compile-tectonic", message):
        main([path_tmp / "doc.tex"])
