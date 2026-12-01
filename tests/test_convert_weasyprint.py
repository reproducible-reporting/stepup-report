# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_weasyprint."""

import shlex

import pytest

from stepup.core.path import Path
from stepup.report.convert_weasyprint import main


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], ["--pdf-variant", "pdf/a-3b"]),
        (["--weasyprint-args="], []),
        (["--weasyprint-args=-u x"], ["-u", "x"]),
    ],
)
def test_main_weasyprint_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted option falls back to the variable, while an empty one adds nothing."""
    commands = []
    monkeypatch.setattr(
        "stepup.report.convert_weasyprint.run_subprocess",
        lambda command: commands.append(shlex.split(command)),
    )
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT", "weasyprint")
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT_ARGS", "--pdf-variant pdf/a-3b")
    path_html = path_tmp / "doc.html"
    path_html.write_text("<html><body></body></html>", encoding="utf-8")
    main([path_html, *option])
    (argv,) = commands
    assert argv == ["weasyprint", *extra, path_html, path_tmp / "doc.pdf"]
