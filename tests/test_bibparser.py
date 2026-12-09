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
        "macro",
        "missing_comma",
        "preamble",
        "repeated_field",
        "repeated_field_case",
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


@pytest.mark.parametrize(
    ("value", "formatted"),
    [
        ("jan", "month = jan"),
        ("Feb", "month = feb"),
        ("DEC", "month = dec"),
        ("{mar}", "month = mar"),
        ('"apr"', "month = apr"),
        ("{March}", "month = {March}"),
        ("{3}", "month = {3}"),
        ("3", "month = {3}"),
    ],
)
def test_month(value: str, formatted: str) -> None:
    """Test that the month macros are written without braces, and other months with braces."""
    entries = parse_bib(f"@article{{key1,\n  title = {{Title}},\n  month = {value},\n}}\n")
    text = format_bib(entries)
    assert f"\n {formatted}" in text
    assert parse_bib(text) == entries


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("journal", "jcp"),
        ("month", "sept"),
        ("volume", "A1"),
    ],
)
def test_macro_error(field: str, value: str) -> None:
    """Test that a macro other than a month abbreviation is rejected with a clear message."""
    text = f"@article{{key1,\n  title = {{Title}},\n  {field} = {value},\n}}\n"
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bib(text)
    message = str(exc_info.value)
    assert "key1" in message
    assert f"{field} = {value}" in message
    assert "line 3" in message


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("doi = {10.1000/first}", "doi = {10.1000/second}"),
        ("doi = {10.1000/same}", "doi = {10.1000/same}"),
        ("doi = {10.1000/same}", "DOI = {10.1000/same}"),
        ("month = jan", "month = {feb}"),
    ],
)
def test_repeated_field_error(first: str, second: str) -> None:
    """Test that a repeated field is rejected, even with the same value or name in another case."""
    text = f"@article{{key1,\n  {first},\n  title = {{Title}},\n  {second},\n}}\n"
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bib(text)
    message = str(exc_info.value)
    assert "key1" in message
    assert f"field {first.split(maxsplit=1)[0].lower()} twice" in message
    assert "lines 2 and 4" in message
