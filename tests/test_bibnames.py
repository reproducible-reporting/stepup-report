# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.bibnames."""

import pytest

from stepup.report.bibnames import BibtexName, BibtexNameError, split_name, split_names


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
# and the two deviations from BibTeX documented in stepup.report.bibnames.
@pytest.mark.parametrize(
    ("name", "first", "von", "last", "jr"),
    [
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
        ("Smith,", "", "", "Smith", ""),
        (", John", "John", "", "", ""),
        (",", "", "", "", ""),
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
        ("Smith-Jones, John", "John", "", "Smith-Jones", ""),
        ("Jean-Paul Sartre", "Jean-Paul", "", "Sartre", ""),
        ("jean-paul Sartre", "", "jean-paul", "Sartre", ""),
        ("Ludwig van-Beethoven", "Ludwig", "van", "Beethoven", ""),
        ("John~Smith", "John", "", "Smith", ""),
        ("Ali~de~Smith", "Ali", "de", "Smith", ""),
        # Separators within a part are kept, the ones around it are dropped.
        ("  Johannes\nDiderik  van~der\tWaals ", "Johannes\nDiderik", "van~der", "Waals", ""),
        # Unlike BibTeX, letters outside ASCII have a case.
        ("Ali Ödegaard Smith", "Ali Ödegaard", "", "Smith", ""),
        ("Ali ödegaard Smith", "Ali", "ödegaard", "Smith", ""),
    ],
)
def test_split_name(name: str, first: str, von: str, last: str, jr: str):
    assert split_name(name) == BibtexName(first, von, last, jr)


@pytest.mark.parametrize("name", ["Smith, John, Jr, Extra", "a,b,c,d", ",,,"])
def test_split_name_too_many_commas(name: str):
    with pytest.raises(BibtexNameError, match="Too many commas"):
        split_name(name)
