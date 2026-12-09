# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.bibtex_parser."""

import json

import attrs
import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.pytest import overwrite_expected_requested
from stepup.report.bibtex_parser import BibtexEntry, BibtexParseError, format_bibtex, parse_bibtex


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
    """Test the BibTeX parser on an example."""
    with open(f"tests/bibtex_parser/correct/{name}.bib", encoding="utf-8") as fp:
        entries = parse_bibtex(fp.read())

    # Compare against expected output, including the line numbers.
    data = [attrs.asdict(entry) for entry in entries]
    if overwrite_expected_requested():
        with open(
            f"tests/bibtex_parser/correct/{name}.json", "w", encoding="utf-8", newline="\n"
        ) as fp:
            json.dump(data, fp, indent=2)
            fp.write("\n")
    else:
        with open(f"tests/bibtex_parser/correct/{name}.json", encoding="utf-8") as fp:
            expected = json.load(fp)
        assert data == expected

    # Consistency check: re-format and parse again
    formatted = format_bibtex(entries)
    entries2 = parse_bibtex(formatted)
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
    """Test the BibTeX parser on an example that should raise an error."""
    with open(f"tests/bibtex_parser/wrong/{name}.bib", encoding="utf-8") as fp:
        text = fp.read()
    with pytest.raises(BibtexParseError) as exc_info:
        parse_bibtex(text)
    assert isinstance(exc_info.value, ReportedError)
    assert message in str(exc_info.value)


def test_unexpected_eof() -> None:
    """Test the message for a file that ends inside an entry."""
    text = "@misc{key1}\n\n@article{key2,\n  title = {Title"
    with pytest.raises(BibtexParseError, match="ends inside the entry that starts on line 3"):
        parse_bibtex(text)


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
    entries = parse_bibtex(f"@article{{key1,\n  title = {{Title}},\n  month = {value},\n}}\n")
    text = format_bibtex(entries)
    assert f"\n {formatted}" in text
    assert parse_bibtex(text) == entries


def test_format_layout() -> None:
    """Test the layout documented in the docstring of `stepup.report.api.sanitize_bibtex`."""
    entries = parse_bibtex(
        "@ARTICLE{Smith2020, Title = {A Title}, MONTH = {jan}, author = {Smith, John}}"
        '@Book{doe2021,\n\n    year = "2021",\n    publisher = {Pub}\n}\n\n\n'
    )
    assert format_bibtex(entries) == (
        "@article{Smith2020,\n"
        " author = {Smith, John},\n"
        " month = jan,\n"
        " title = {A Title}\n"
        "}\n"
        "\n"
        "@book{doe2021,\n"
        " publisher = {Pub},\n"
        " year = {2021}\n"
        "}\n"
    )


def test_format_empty() -> None:
    """Test that no entries are formatted as an empty file."""
    assert format_bibtex([]) == ""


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
        parse_bibtex(text)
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
        parse_bibtex(text)
    message = str(exc_info.value)
    assert "key1" in message
    assert f"field {first.split(maxsplit=1)[0].lower()} twice" in message
    assert "lines 2 and 4" in message


@pytest.mark.parametrize("name", ["__markedentry", "__KEY__", "__etype__"])
def test_dunder_field(name: str) -> None:
    """Test that field names starting with two underscores are accepted.

    JabRef 2 and 3 wrote a field `__markedentry` for marked entries.
    """
    text = f"@article{{key1,\n  {name} = {{[user:1]}},\n}}\n"
    assert parse_bibtex(text) == [BibtexEntry("article", "key1", {name.lower(): "[user:1]"})]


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
    assert parse_bibtex(text) == [BibtexEntry("misc", "key1")]
