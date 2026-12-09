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
        "concatenation",
        "external",
        "jabref",
        "junk",
        "mixed",
        "no_fields",
        "quotes",
        "realistic",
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
    ("name", "message"),
    [
        ("comment_at", "The @comment block on line 1 contains an @"),
        ("comment_parens", "Unexpected input in BibTeX on line 1, column 9"),
        ("concatenation_macro", "concatenates the BibTeX macro jan"),
        ("crossref", "Entry child on line 4 has a field CrossRef, which is not supported"),
        ("crossref_empty", "Entry child on line 3 has a field crossref, which is not supported"),
        ("escaped_brace", "ends inside the entry that starts on line 1"),
        ("escaped_quote", "Unexpected input in BibTeX on line 2, column 23"),
        ("identifier_without_comma", "Unexpected input in BibTeX on line 2, column 2"),
        ("macro", "field journal = jcp with a BibTeX macro"),
        ("missing_comma", "Unexpected input in BibTeX on line 4, column 2"),
        ("percent_at", "Line 1 contains a % followed by an @"),
        ("percent_at_entry", "Line 3 contains a % followed by an @"),
        ("preamble", "The @PREAMBLE on line 1 is not supported"),
        ("quoted_brace", "Unexpected input in BibTeX on line 2, column 23"),
        ("repeated_field", "field doi twice"),
        ("repeated_field_case", "field title twice"),
        ("string", "The @string on line 1 is not supported"),
        ("unclosed1", "ends inside the entry that starts on line 1"),
        ("unclosed2", "Unexpected input in BibTeX on line 12, column 1"),
    ],
)
def test_wrong(name: str, message: str) -> None:
    """Test bibparser on an example that should raise an error."""
    with open(f"tests/bibparser/wrong/{name}.bib", encoding="utf-8") as fp:
        text = fp.read()
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bib(text)
    assert isinstance(exc_info.value, ReportedError)
    assert message in str(exc_info.value)


def test_unexpected_eof() -> None:
    """Test the message for a file that ends inside an entry."""
    text = "@misc{key1}\n\n@article{key2,\n  title = {Title"
    with pytest.raises(BibtexParseError, match="ends inside the entry that starts on line 3"):
        parse_bib(text)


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


@pytest.mark.parametrize("name", ["__KEY__", "__key__", "__ETYPE__", "__Etype__"])
def test_reserved_field_error(name: str) -> None:
    """Test that a field with the name of an internal key is rejected, in any case."""
    text = f"@article{{key1,\n  title = {{Title}},\n  {name} = {{value}},\n}}\n"
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bib(text)
    message = str(exc_info.value)
    assert "key1" in message
    assert "line 3" in message
    assert f"field {name}," in message


def test_other_dunder_field() -> None:
    """Test that other field names starting with two underscores are accepted.

    JabRef 2 and 3 wrote a field `__markedentry` for marked entries.
    """
    text = "@article{key1,\n  __markedentry = {[user:1]},\n}\n"
    assert parse_bib(text) == [
        {"__markedentry": "[user:1]", "__ETYPE__": "article", "__KEY__": "key1"}
    ]


@pytest.mark.parametrize(
    "text",
    [
        "@misc{key1}\n% A final comment without a newline",
        "@misc{key1}\nFinal text without a newline",
        "﻿@misc{key1}\n",
        "﻿% A comment after a byte order mark\n@misc{key1}\n",
    ],
)
def test_text_outside_entries(text: str) -> None:
    """Test cases of ignored text that the pre-commit hooks would remove from a fixture."""
    assert parse_bib(text) == [{"__ETYPE__": "misc", "__KEY__": "key1"}]
