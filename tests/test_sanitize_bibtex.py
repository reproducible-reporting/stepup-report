# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.sanitize_bibtex."""

import contextlib

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.core.pytest import overwrite_expected_requested
from stepup.report.sanitize_bibtex import brace_words
from stepup.report.sanitize_bibtex import main as sanitize_bibtex_main


@pytest.mark.parametrize(
    "name",
    [
        "abbreviate-journals",
        "aux-empty",
        "aux-missing",
        "aux-unused",
        "brace-title-words",
        "drop-entries",
        "duplicate-doi-ignore",
        "duplicate-doi-fail",
        "duplicate-doi-merge-fail",
        "duplicate-doi-merge-pass",
        "math",
        "minimal",
        "month-macro",
        "normalize-doi",
        "normalize-whitespace",
        "pages-empty",
        "pages-range-broken",
        "pages-range1",
        "pages-range2",
        "pages-strip",
        "policy-may",
        "policy-must-fail",
        "policy-must-pass",
        "preserve-commands",
        "sort",
        "sort-missing-fields",
        "strip-braces",
    ],
)
def test_example(name: str):
    args = ["input.bib", "current.bib"]
    with contextlib.chdir(f"tests/bibsane/{name}"):
        path_config = Path("bibsane.yaml")
        if path_config.exists():
            args += ["--config", str(path_config)]
        path_aux = Path("document.aux")
        if path_aux.exists():
            args += ["--aux", str(path_aux)]

        Path("current.bib").remove_p()
        with (
            open("current.out", "w", encoding="utf-8", newline="\n") as f_out,
            contextlib.redirect_stdout(f_out),
        ):
            sanitize_bibtex_main(args)

        for suffix in ["out", "bib"]:
            path_expected = Path(f"expected.{suffix}")
            path_current = Path(f"current.{suffix}")
            if overwrite_expected_requested():
                if path_current.exists():
                    path_current.copy(path_expected)
            elif path_expected.exists():
                assert path_current.exists()
                with open(path_current, encoding="utf-8") as f:
                    current = f.read()
                with open(path_expected, encoding="utf-8") as f:
                    expected = f.read()
                assert current == expected
            else:
                assert not path_current.exists()


def test_brace_word():
    assert brace_words("word WORD") == "word {WORD}"
    assert brace_words("This is CamelCase") == "This is {CamelCase}"
    assert brace_words("Chemical formula CO2") == "Chemical formula {CO2}"


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ("- sort\n", "Expecting a mapping at the top level of .*bibsane.yaml', got list."),
        ("duplicate_key: maybe\n", "invalid value for type, expected DuplicatePolicy"),
    ],
)
def test_main_invalid_config(
    path_tmp: Path, capsys: pytest.CaptureFixture, config: str, message: str
):
    Path("tests/bibsane/minimal/input.bib").copy(path_tmp / "input.bib")
    path_config = path_tmp / "bibsane.yaml"
    path_config.write_text(config, encoding="utf-8")
    with raises_reported_error(capsys, "sr-sanitize-bibtex", message):
        sanitize_bibtex_main(
            [path_tmp / "input.bib", path_tmp / "out.bib", "--config", path_config]
        )
    assert not (path_tmp / "out.bib").exists()


def test_main_parse_error(path_tmp: Path, capsys: pytest.CaptureFixture):
    Path("tests/bibparser/wrong/missing_comma.bib").copy(path_tmp / "input.bib")
    with raises_reported_error(capsys, "sr-sanitize-bibtex", "Unexpected"):
        sanitize_bibtex_main([path_tmp / "input.bib", path_tmp / "out.bib"])
    assert not (path_tmp / "out.bib").exists()
