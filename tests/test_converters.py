# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.converters."""

import os

import pytest

from stepup.core.exceptions import StepUpError
from stepup.report.converters import css_files, is_url, jpeg_quality, latex_args, latex_maxrep


@pytest.mark.parametrize(("value", "quality"), [("1", 1), ("80", 80), (100, 100)])
def test_jpeg_quality(value: str | int, quality: int):
    assert jpeg_quality(value) == quality


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("0", "must be strictly positive, got '0'"),
        ("101", "must be at most 100, got '101'"),
        (1000, "must be at most 100, got 1000"),
        ("high", "must be an integer, got 'high'"),
    ],
)
def test_jpeg_quality_invalid(value: str | int, message: str):
    with pytest.raises(StepUpError) as excinfo:
        jpeg_quality(value)
    assert str(excinfo.value) == message


@pytest.mark.parametrize(("value", "maxrep"), [("2", 2), ("5", 5), (10, 10)])
def test_latex_maxrep(value: str | int, maxrep: int):
    assert latex_maxrep(value) == maxrep


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("0", "must be an integer of at least 2, got '0'"),
        ("1", "must be an integer of at least 2, got '1'"),
        (1, "must be an integer of at least 2, got 1"),
        ("many", "must be an integer of at least 2, got 'many'"),
    ],
)
def test_latex_maxrep_invalid(value: str | int, message: str):
    with pytest.raises(StepUpError) as excinfo:
        latex_maxrep(value)
    assert str(excinfo.value) == message


@pytest.mark.parametrize(
    ("value", "paths"),
    [
        ("", []),
        ("a.css", ["a.css"]),
        (f" a.css {os.pathsep}{os.pathsep}dir/b.CSS", ["a.css", "dir/b.CSS"]),
        (f"${{CSS}}{os.pathsep}${{DIR}}/a.css", ["${CSS}", "${DIR}/a.css"]),
        (["a.css", "b.css"], ["a.css", "b.css"]),
    ],
)
def test_css_files(value: str | list[str], paths: list[str]):
    assert css_files(value) == paths


@pytest.mark.parametrize(
    ("value", "path"),
    [("a.txt", "a.txt"), (f"a.css{os.pathsep}style", "style"), (["a.css", "b.html"], "b.html")],
)
def test_css_files_invalid(value: str | list[str], path: str):
    with pytest.raises(StepUpError) as excinfo:
        css_files(value)
    assert str(excinfo.value) == f"must contain only files with the extension `.css`, got {path!r}"


def test_css_files_url():
    """A URL is a list item here, because a string is split at the colon of the scheme on POSIX."""
    with pytest.raises(StepUpError) as excinfo:
        css_files(["a.css", "https://example.com/b.css"])
    assert str(excinfo.value) == (
        "must contain only local files, not URLs, got 'https://example.com/b.css'"
    )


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
