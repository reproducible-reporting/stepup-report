# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.bibtex_log."""

import pytest
from report_common import local_file

from stepup.report.bibtex_log import DEFAULT_MESSAGE, parse_bibtex_log, read_bibtex_log_files

BIBTEX_BLG1 = """\
This is BibTeX, Version 0.99d (TeX Live 2022/CVE-2023-32700 patched)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: article.aux
The style file: achemso.bst
Reallocated singl_function (elt_size=4) to 100 items from 50.
Database file #1: acs-article.bib
Database file #2: references.bib
I was expecting a `{' or a `('---line 12 of file references.bib
 :
 : @article{SomeAuthor1999,
(Error may have been on previous line)
I'm skipping whatever remains of this entry
achemso 2022-11-25 v3.13f
You've used 62 entries,
            2538 wiz_defined-function locations,
            1232 strings with 23159 characters,
and the built_in function-call counts, 27532 in all, are:
"""

BIBTEX_BLG1_MESSAGE = """\
I was expecting a `{' or a `('---line 12 of file references.bib
 :
 : @article{SomeAuthor1999,
(Error may have been on previous line)
I'm skipping whatever remains of this entry
"""


def test_parse_bibtex_log1(tmpdir):
    with local_file(BIBTEX_BLG1, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src == "references.bib"
    assert error_info.line == 12
    assert error_info.message == BIBTEX_BLG1_MESSAGE.strip()


BIBTEX_BLG2 = """\
This is BibTeX, Version 0.99d (TeX Live 2022/CVE-2023-32700 patched)
There are not obvious problems in the log file.
"""


def test_parse_bibtex_log2(tmpdir):
    with local_file(BIBTEX_BLG2, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src is None
    assert error_info.line is None
    assert error_info.message == DEFAULT_MESSAGE.format(path="bibtex.blg")


BIBTEX_BLG3 = r"""\
This is BibTeX, Version 0.99d (TeX Live 2023)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: reply.aux
I found no \bibstyle command---while reading file reply.aux
You've used 15 entries,
            0 wiz_defined-function locations,
            114 strings with 812 characters,
and the built_in function-call counts, 0 in all, are:
"""


def test_parse_bibtex_log3(tmpdir):
    with local_file(BIBTEX_BLG3, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src == "reply.aux"
    assert error_info.line is None
    assert error_info.message == r"I found no \bibstyle command---while reading file reply.aux"


BIBTEX_BLG4 = r"""\
This is BibTeX, Version 0.99d (TeX Live 2023)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: article.aux
The style file: achemso.bst
White space in argument---line 78 of file article.aux
 : \citation{lagauche_thermodynamic_2017
 :                                       pigeon_revisiting_2022}
I'm skipping whatever remains of this command
Reallocated singl_function (elt_size=4) to 100 items from 50.
"""


BLG_ERROR4 = """\
White space in argument---line 78 of file article.aux
 : \\citation{lagauche_thermodynamic_2017
 :                                       pigeon_revisiting_2022}
I'm skipping whatever remains of this command"""


def test_parse_bibtex_log4(tmpdir):
    with local_file(BIBTEX_BLG4, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    print(error_info)
    assert error_info.program == "BibTeX"
    assert error_info.src == "article.aux"
    assert error_info.line == 78
    assert error_info.message == BLG_ERROR4


BIBTEX_BLG_NO_STYLE = r"""This is BibTeX, Version 0.99e (TeX Live 2026)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: q.aux
I couldn't open style file nostyle.bst
---line 3 of file q.aux
 : \bibstyle{nostyle
 :                  }
I'm skipping whatever remains of this command
I found no style file---while reading file q.aux
You've used 1 entry,
            0 wiz_defined-function locations,
            86 strings with 488 characters,
and the built_in function-call counts, 0 in all, are:
= -- 0
(There were 2 error messages)
"""

BLG_ERROR_NO_STYLE = r"""I couldn't open style file nostyle.bst
---line 3 of file q.aux
 : \bibstyle{nostyle
 :                  }
I'm skipping whatever remains of this command"""


def test_parse_bibtex_log_no_style(tmpdir):
    with local_file(BIBTEX_BLG_NO_STYLE, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src == "q.aux"
    assert error_info.line == 3
    assert error_info.message == BLG_ERROR_NO_STYLE


BIBTEX_BLG_NO_DATABASE = r"""This is BibTeX, Version 0.99e (TeX Live 2026)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: q.aux
The style file: plain.bst
I couldn't open database file nodb.bib
---line 4 of file q.aux
 : \bibdata{nodb
 :              }
I'm skipping whatever remains of this command
I found no database files---while reading file q.aux
Warning--I didn't find a database entry for "a"
You've used 0 entries,
            2118 wiz_defined-function locations,
            498 strings with 3980 characters,
and the built_in function-call counts, 18 in all, are:
= -- 0
(There were 2 error messages)
"""

BLG_ERROR_NO_DATABASE = r"""I couldn't open database file nodb.bib
---line 4 of file q.aux
 : \bibdata{nodb
 :              }
I'm skipping whatever remains of this command"""


def test_parse_bibtex_log_no_database(tmpdir):
    with local_file(BIBTEX_BLG_NO_DATABASE, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src == "q.aux"
    assert error_info.line == 4
    assert error_info.message == BLG_ERROR_NO_DATABASE


BIBTEX_BLG_NO_CITATION = r"""This is BibTeX, Version 0.99e (TeX Live 2026)
Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
The top-level auxiliary file: q.aux
The style file: plain.bst
I found no \citation commands---while reading file q.aux
Database file #1: refs.bib
You've used 0 entries,
            2118 wiz_defined-function locations,
            497 strings with 3979 characters,
and the built_in function-call counts, 18 in all, are:
= -- 0
(There was 1 error message)
"""


def test_parse_bibtex_log_no_citation(tmpdir):
    with local_file(BIBTEX_BLG_NO_CITATION, "bibtex.blg", tmpdir):
        error_info = parse_bibtex_log("bibtex.blg")
    assert error_info.program == "BibTeX"
    assert error_info.src == "q.aux"
    assert error_info.line is None
    assert error_info.message == r"I found no \citation commands---while reading file q.aux"


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (BIBTEX_BLG1, ["achemso.bst", "acs-article.bib", "references.bib"]),
        (BIBTEX_BLG_NO_STYLE, []),
        (BIBTEX_BLG_NO_DATABASE, ["plain.bst"]),
        (BIBTEX_BLG_NO_CITATION, ["plain.bst", "refs.bib"]),
    ],
)
def test_read_bibtex_log_files(tmpdir, text: str, names: list[str]):
    with local_file(text, "bibtex.blg", tmpdir):
        assert read_bibtex_log_files("bibtex.blg") == names


def test_read_bibtex_log_files_paths(tmpdir):
    text = (
        "This is BibTeX, Version 0.99e (TeX Live 2026)\n"
        "The top-level auxiliary file: paper.aux\n"
        "The style file: sub/my style.bst\n"
        "Database file #1: ../refs.v2.bib\n"
    )
    with local_file(text, "bibtex.blg", tmpdir):
        assert read_bibtex_log_files("bibtex.blg") == ["sub/my style.bst", "../refs.v2.bib"]
