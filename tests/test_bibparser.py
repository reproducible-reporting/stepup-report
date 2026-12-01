# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.bibparser."""

import json

import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.pytest import overwrite_expected_requested
from stepup.report.bibparser import BibtexParseError, format_bib, parse_bib


@pytest.mark.parametrize(
    "name",
    [
        "mixed",
        "realistic",
        "external",
    ],
)
def test_correct(name: str) -> None:
    """Test bibparser on an example."""
    with open(f"tests/bibparser/correct/{name}.bib", encoding="utf-8") as fp:
        entries = parse_bib(fp.read())

    # Compare against expected output
    if overwrite_expected_requested():
        with open(
            f"tests/bibparser/correct/{name}.json", "w", encoding="utf-8", newline="\n"
        ) as fp:
            json.dump(entries, fp, indent=2)
            fp.write("\n")
    else:
        with open(f"tests/bibparser/correct/{name}.json", encoding="utf-8") as fp:
            expected = json.load(fp)
        assert entries == expected

    # Consistency check: re-format and parse again
    formatted = format_bib(entries)
    entries2 = parse_bib(formatted)
    assert entries == entries2


@pytest.mark.parametrize(
    "name",
    [
        "comment",
        "identifier_without_comma",
        "missing_comma",
        "preamble",
        "string",
        "unclosed1",
        "unclosed2",
    ],
)
def test_wrong(name: str) -> None:
    """Test bibparser on an example that should raise an error."""
    with open(f"tests/bibparser/wrong/{name}.bib", encoding="utf-8") as fp:
        text = fp.read()
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bib(text)
    assert isinstance(exc_info.value, ReportedError)
