# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.converters."""

import pytest

from stepup.core.exceptions import StepUpError
from stepup.report.converters import is_url, latex_args


@pytest.mark.parametrize(
    ("path", "url"),
    [
        ("https://example.com/a.css", True),
        ("https:/example.com/a.css", True),
        ("file:///home/a.css", True),
        ("a.css", False),
        ("dir/a.css", False),
        ("/home/a.css", False),
        ("C:/a.css", False),
        ("C:\\a.css", False),
        ("${CDN}/a.css", False),
    ],
)
def test_is_url(path: str, url: bool):
    assert is_url(path) is url


@pytest.mark.parametrize(
    ("value", "words"),
    [
        ("", []),
        ("-shell-escape -synctex=1", ["-shell-escape", "-synctex=1"]),
        ("-file-line-error -file-line-error-style", ["-file-line-error", "-file-line-error-style"]),
        (
            "-no-shell-escape -ini -in -no-p -no- -c-style-errors -no-check",
            ["-no-shell-escape", "-ini", "-in", "-no-p", "-no-", "-c-style-errors", "-no-check"],
        ),
        ("-halt-on-error nonstopmode", ["-halt-on-error", "nonstopmode"]),
        (["-output-comment", "my doc"], ["-output-comment", "my doc"]),
        (
            "-output-comment=x -output-driver=x -output- -debug-format -job- -de -a",
            [
                "-output-comment=x",
                "-output-driver=x",
                "-output-",
                "-debug-format",
                "-job-",
                "-de",
                "-a",
            ],
        ),
    ],
)
def test_latex_args(value: str | list[str], words: list[str]):
    assert latex_args(value) == words


@pytest.mark.parametrize(
    "word",
    [
        "-interaction=nonstopmode",
        "--interaction=batchmode",
        "-interaction",
        "-intera=scrollmode",
        "-int=scrollmode",
        "-interaction=errorstopmode",
        "-no-file-line-error",
        "--no-file-line-error",
        "-no-file-line-error-style",
        "-no-file-line",
        "-no-fi",
        "-no-f",
        "-jobname=x",
        "--jobname",
        "-j",
        "--job-name=x",
        "-job-n",
        "-output-directory=x",
        "--output-directory",
        "-output-d",
        "-output-format=dvi",
        "-output-f",
        "-aux-directory=x",
        "--au",
        "-draftmode",
        "-d",
        "-no-pdf",
        "--no-pdf",
        "-no-pd",
        "--no-c-style-errors",
        "-no-c-style",
        "-no-c",
    ],
)
def test_latex_args_rejected(word: str):
    with pytest.raises(StepUpError) as excinfo:
        latex_args(["-shell-escape", word])
    assert str(excinfo.value).startswith(f"must not contain {word!r}, because sr-compile-latex ")


def test_latex_args_unbalanced_quote():
    with pytest.raises(StepUpError, match=r"^cannot be split like a shell command"):
        latex_args("-output-comment='my doc")
