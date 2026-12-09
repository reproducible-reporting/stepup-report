# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.bibtex_names."""

import re

import attrs
import pytest

from stepup.report.bibtex_names import (
    BibtexName,
    BibtexNameError,
    normalize_name,
    split_name,
    split_names,
)


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        ("", []),
        (" \n", []),
        ("John Smith", ["John Smith"]),
        ("Alice Anderson and Bob", ["Alice Anderson", "Bob"]),
        ("Smith, John and others", ["Smith, John", "others"]),
        # The separator is case-insensitive and needs whitespace on both sides.
        ("A AND B aNd C", ["A", "B", "C"]),
        ("A and\tB\nand  C", ["A", "B", "C"]),
        ("Anderson and{e} Band", ["Anderson and{e} Band"]),
        # The separator is ignored inside braces.
        ("A and {B and C} and D", ["A", "{B and C}", "D"]),
        ("c {and} d", ["c {and} d"]),
    ],
)
def test_split_names(names: str, expected: list[str]):
    assert split_names(names) == expected


# These cases were checked with format.name$ in BibTeX 0.99e from TeX Live 2026,
# apart from the separators between words,
# which BibTeX replaces by a space or a tie (~) in its output,
# and the two deviations from BibTeX documented in stepup.report.bibtex_names.
SPLIT_NAME_CASES = [
    # First von Last
    ("John Smith", "John", "", "Smith", ""),
    ("J. Smith", "J.", "", "Smith", ""),
    ("Smith", "", "", "Smith", ""),
    ("smith", "", "", "smith", ""),
    ("Johannes Diderik van der Waals", "Johannes Diderik", "van der", "Waals", ""),
    ("Jean de La Fontaine", "Jean", "de", "La Fontaine", ""),
    (
        "Charles Louis Xavier Joseph de la Vallee Poussin",
        "Charles Louis Xavier Joseph",
        "de la",
        "Vallee Poussin",
        "",
    ),
    ("A b C d E", "A", "b C d", "E", ""),
    ("a b c", "", "a b", "c", ""),
    ("Henry Ford Jr.", "Henry Ford", "", "Jr.", ""),
    # von Last, First
    ("Smith, John", "John", "", "Smith", ""),
    ("van der Waals, Johannes Diderik", "Johannes Diderik", "van der", "Waals", ""),
    ("De la Fontaine, Jean", "Jean", "De la", "Fontaine", ""),
    ("de La Fontaine, Jean", "Jean", "de", "La Fontaine", ""),
    (", John", "John", "", "", ""),
    ("", "", "", "", ""),
    # von Last, Jr, First
    ("Ford, Jr., Henry", "Henry", "", "Ford", "Jr."),
    ("Jones, , John", "John", "", "Jones", ""),
    # Commas inside braces do not count.
    ("{Barnes, Noble and Co.}", "", "", "{Barnes, Noble and Co.}", ""),
    ("Ford, Jr., {Henry, Extra}", "{Henry, Extra}", "", "Ford", "Jr."),
    # Brace groups
    ("{World Health Organization}", "", "", "{World Health Organization}", ""),
    ("{van der Waals}, J. D.", "J. D.", "", "{van der Waals}", ""),
    ("J. D. {van der Waals}", "J. D.", "", "{van der Waals}", ""),
    ("Ali {de Smith}", "Ali", "", "{de Smith}", ""),
    ("Ali {Ozt}urk Smith", "Ali", "{Ozt}urk", "Smith", ""),
    ("Ali {ozt}Urk Smith", "Ali {ozt}Urk", "", "Smith", ""),
    ("Ali {}van Smith", "Ali", "{}van", "Smith", ""),
    ("Ali 1van Smith", "Ali", "1van", "Smith", ""),
    # Special characters
    ('{\\"O}zt{\\"u}rk, Ali', "Ali", "", '{\\"O}zt{\\"u}rk', ""),
    ('Ali {\\"o}zt{\\"u}rk Smith', "Ali", '{\\"o}zt{\\"u}rk', "Smith", ""),
    ('Ali \\"Ozt\\"urk', "Ali", "", '\\"Ozt\\"urk', ""),
    ('Ali \\"{O}zturk Smith', "Ali", '\\"{O}zturk', "Smith", ""),
    ("Ali {\\aa}berg Smith", "Ali", "{\\aa}berg", "Smith", ""),
    ("Ali {\\AA}berg Smith", "Ali {\\AA}berg", "", "Smith", ""),
    ("Ali {\\ss}mith Smith", "Ali", "{\\ss}mith", "Smith", ""),
    ("{\\relax Ch}ristopher Smith", "{\\relax Ch}ristopher", "", "Smith", ""),
    ("Ali {\\relax}van Smith", "Ali {\\relax}van", "", "Smith", ""),
    # Hyphens and ties
    ("John Smith-Jones", "John", "", "Smith-Jones", ""),
    ("John Paul Smith-Jones-Brown", "John Paul", "", "Smith-Jones-Brown", ""),
    # A separator joins words with a hyphen when its first character is a hyphen.
    ("John Smith- Jones", "John", "", "Smith- Jones", ""),
    ("John Smith-\n  Jones", "John", "", "Smith-\n  Jones", ""),
    ("John Smith-~Jones", "John", "", "Smith-~Jones", ""),
    ("John Smith -Jones", "John Smith", "", "Jones", ""),
    ("John Smith~-Jones", "John Smith", "", "Jones", ""),
    ("Smith-Jones, John", "John", "", "Smith-Jones", ""),
    ("Jean-Paul Sartre", "Jean-Paul", "", "Sartre", ""),
    ("jean-paul Sartre", "", "jean-paul", "Sartre", ""),
    ("Ludwig van-Beethoven", "Ludwig", "van", "Beethoven", ""),
    ("John~Smith", "John", "", "Smith", ""),
    ("Ali~de~Smith", "Ali", "de", "Smith", ""),
    # Separators within a part are kept, the ones around it are dropped.
    ("  Johannes\nDiderik  van~der\tWaals ", "Johannes\nDiderik", "van~der", "Waals", ""),
    # Unlike BibTeX 0.99e, letters outside ASCII have a case, as in biber and Typst.
    ("Ali Ödegaard Smith", "Ali Ödegaard", "", "Smith", ""),
    ("Ali ödegaard Smith", "Ali", "ödegaard", "Smith", ""),
    ("Ángel Martín", "Ángel", "", "Martín", ""),
    ("Ömer Faruk Yilmaz", "Ömer Faruk", "", "Yilmaz", ""),
    ("Émile du Châtelet", "Émile", "du", "Châtelet", ""),
]


@pytest.mark.parametrize(("name", "first", "von", "last", "jr"), SPLIT_NAME_CASES)
def test_split_name(name: str, first: str, von: str, last: str, jr: str):
    assert split_name(name) == BibtexName(first, von, last, jr)


@pytest.mark.parametrize("name", ["Smith, John, Jr, Extra", "a,b,c,d", ",,,d"])
def test_split_name_too_many_commas(name: str):
    with pytest.raises(BibtexNameError, match="Too many commas"):
        split_name(name)


# BibTeX 0.99e reports these names as having a comma at the end,
# drops the comma, and exits with status 2.
@pytest.mark.parametrize(
    "name",
    [
        "Smith,",
        "Smith, John,",
        "Smith, Jr,",
        "Van der Waals,",
        "World Health Organization,",
        "Smith, John, -",
        "Smith, John,  ",
        "Smith,,",
        "Adams, Alice, B,",
        ",",
        ",,,",
    ],
)
def test_split_name_trailing_comma(name: str):
    with pytest.raises(BibtexNameError, match="ends with a comma"):
        split_name(name)
    with pytest.raises(BibtexNameError, match="ends with a comma"):
        normalize_name(name)


@pytest.mark.parametrize("name", ["{Smith,}", "Smith, John, {}", "Smith, , John"])
def test_split_name_no_trailing_comma(name: str):
    split_name(name)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("John Smith", "Smith, John"),
        ("Smith, John", "Smith, John"),
        ("Smith", "Smith"),
        ("others", "others"),
        ("Johannes Diderik van der Waals", "van der Waals, Johannes Diderik"),
        ("Jean de La Fontaine", "de La Fontaine, Jean"),
        ("A b C d E", "b C d E, A"),
        ("a b c", "a b c"),
        ("De la Fontaine, Jean", "De la Fontaine, Jean"),
        ("Henry Ford Jr.", "Jr., Henry Ford"),
        ("Ford, Jr., Henry", "Ford, Jr., Henry"),
        ("Jones, , John", "Jones, John"),
        ("{Barnes, Noble and Co.}", "{Barnes, Noble and Co.}"),
        ("{World Health Organization}", "{World Health Organization}"),
        ("J. D. {van der Waals}", "{van der Waals}, J. D."),
        ('Ali {\\"o}zt{\\"u}rk Smith', '{\\"o}zt{\\"u}rk Smith, Ali'),
        # Whitespace is reduced to a single space, hyphens and ties are kept.
        ("  Johannes\nDiderik  van~der\tWaals ", "van~der Waals, Johannes Diderik"),
        ("Jean-Paul Sartre", "Sartre, Jean-Paul"),
        ("John Paul Smith-Jones-Brown", "Smith-Jones-Brown, John Paul"),
        ("John Smith- Jones", "Smith-Jones, John"),
        ("John Smith -Jones", "Jones, John Smith"),
        ("Smith- Jones", "Smith-Jones"),
        ("Ludwig van-Beethoven", "van Beethoven, Ludwig"),
        ("Smith, ~John", "Smith, John"),
        ("Smith, J. -P.", "Smith, J.-P."),
        # Unlike BibTeX 0.99e, letters outside ASCII have a case, as in biber and Typst.
        ("Ángel Martín", "Martín, Ángel"),
        ("Ömer Faruk Yilmaz", "Yilmaz, Ömer Faruk"),
        ("Émile du Châtelet", "du Châtelet, Émile"),
    ],
)
def test_normalize_name(name: str, expected: str):
    assert normalize_name(name) == expected


@pytest.mark.parametrize("name", [case[0] for case in SPLIT_NAME_CASES])
def test_normalize_name_roundtrip(name: str):
    parts = split_name(name)
    if parts.last == "":
        with pytest.raises(BibtexNameError, match="no last name"):
            normalize_name(name)
        return
    normalized = normalize_name(name)
    assert normalize_name(normalized) == normalized
    new_parts = split_name(normalized)
    # Only the separators between words may differ.
    for old, new in zip(attrs.astuple(parts), attrs.astuple(new_parts), strict=True):
        assert re.split(r"[\s~-]+", old) == re.split(r"[\s~-]+", new)


@pytest.mark.parametrize("name", ["Smith, John, Jr, Extra", ", John", ",", "Ford , Jr. ,"])
def test_normalize_name_invalid(name: str):
    with pytest.raises(BibtexNameError):
        normalize_name(name)
