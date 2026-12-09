# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.sanitize_bibtex."""

import contextlib
import io
import re

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.core.pytest import overwrite_expected_requested
from stepup.report.arguments import CITATION_EXTENSIONS
from stepup.report.bibtex_parser import BibtexEntry, BibtexParseError, parse_bibtex
from stepup.report.sanitize_bibtex import (
    CITATION_READERS,
    SanitizeBibtexConfig,
    abbreviate_journal_iso,
    brace_words,
    case_consistent_keys,
    check_duplicate_keys,
    get_doi,
    merge_entries,
    normalize_braces,
    normalize_doi,
    normalize_pages_value,
    parse_aux,
    sort_entries,
)
from stepup.report.sanitize_bibtex import main as sanitize_bibtex_main


@pytest.mark.parametrize(
    "name",
    [
        "abbreviate-journals",
        "aux-drop-cited",
        "aux-empty",
        "aux-ignored-citations",
        "aux-include",
        "aux-missing",
        "aux-nocite-star",
        "aux-revtex41",
        "aux-revtex42",
        "aux-two-documents",
        "aux-unused",
        "brace-title-words",
        "check-names",
        "check-names-pass",
        "config-case",
        "drop-entries",
        "duplicate-doi-ignore",
        "duplicate-doi-prefix-fail",
        "duplicate-doi-fail",
        "duplicate-doi-empty",
        "duplicate-doi-empty-merge",
        "duplicate-doi-merge-cited",
        "duplicate-doi-merge-fail",
        "duplicate-doi-merge-pass",
        "duplicate-key-case",
        "duplicate-key-ignore",
        "duplicate-key-merge",
        "duplicate-key-merge-fail",
        "jabref",
        "math",
        "minimal",
        "month-macro",
        "normalize-braces-latex",
        "normalize-doi",
        "normalize-doi-brace",
        "normalize-doi-prefixes",
        "normalize-names",
        "normalize-names-invalid",
        "normalize-names-merge",
        "normalize-whitespace",
        "pages-dashes",
        "pages-decreasing",
        "pages-empty",
        "pages-labels",
        "pages-no-dashes",
        "pages-range1",
        "pages-range2",
        "pages-range3",
        "pages-strip",
        "policy-may",
        "policy-must-fail",
        "policy-must-pass",
        "preserve-commands",
        "sort",
        "sort-missing-fields",
        "sort-too-many-commas",
        "strip-braces",
    ],
)
def test_example(path_tmp: Path, name: str):
    args = ["input.bib", "current.bib"]
    with contextlib.chdir(f"tests/sanitize_bibtex/{name}"):
        path_config = Path("sanitize_bibtex.yaml")
        if path_config.exists():
            args += ["--config", str(path_config)]
        paths_aux = sorted(path.name for path in Path(".").glob("document*.aux"))
        if len(paths_aux) > 0:
            args += ["--cites", *paths_aux]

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

        # A second cleanup of the result changes nothing.
        if path_current.exists():
            args[:2] = ["current.bib", str(path_tmp / "again.bib")]
            with contextlib.redirect_stdout(io.StringIO()):
                assert sanitize_bibtex_main(args) == 0
            assert (path_tmp / "again.bib").read_text(encoding="utf-8") == path_current.read_text(
                encoding="utf-8"
            )


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        # Words with a capital beyond the first character are wrapped.
        ("word WORD", "word {WORD}"),
        ("This is CamelCase", "This is {CamelCase}"),
        ("Chemical formula CO2", "Chemical formula {CO2}"),
        ("IOData: tool", "{IOData:} tool"),
        ("The DFT-D3 method", "The {DFT-D3} method"),
        ("iPhone", "{iPhone}"),
        ("Ab initio", "Ab initio"),
        ("R\\&D costs", "{R\\&D} costs"),
        # Leading escaped characters stay outside the braces,
        # because BibTeX changes the case in a group that starts with a backslash.
        ("The \\#MeToo Movement", "The \\#{MeToo} Movement"),
        ("\\$5B Deals", "\\${5B} Deals"),
        ("a \\#\\$Metoo", "a \\#\\${Metoo}"),
        ("\\#hashtag", "\\#hashtag"),
        # Whitespace is preserved.
        ("a  b\tAB", "a  b\t{AB}"),
        # LaTeX commands, their arguments and math are copied verbatim.
        ("\\emph{in vitro} study", "\\emph{in vitro} study"),
        ("\\textit {in vitro} study", "\\textit {in vitro} study"),
        ("\\LaTeX{} Companion", "\\LaTeX{} Companion"),
        ("$\\mathrm{CO}_{2}$", "$\\mathrm{CO}_{2}$"),
        ("$$x^{2}$$ and \\(y_{i}\\)", "$$x^{2}$$ and \\(y_{i}\\)"),
        ("The \\{x\\} set", "The \\{x\\} set"),
        ('Schr{\\"o}dinger', 'Schr{\\"o}dinger'),
        ('M\\"{o}ssbauer', 'M\\"{o}ssbauer'),
        ('{\\"O}ber', '{\\"O}ber'),
        ("{\\'e}tude", "{\\'e}tude"),
        ("$\\alpha$-HeLix", "$\\alpha$-HeLix"),
        # Groups protecting capitals are kept.
        ("{Gaussian} basis sets for {B} atoms", "{Gaussian} basis sets for {B} atoms"),
        ("An Example {Book Title}", "An Example {Book Title}"),
        ("{A Sample Article Title}", "{A Sample Article Title}"),
        ("{pH}-dependent", "{pH}-dependent"),
        ("{AIChE} J.", "{AIChE} J."),
        # Redundant groups are removed, doubled groups lose one pair.
        ("{in vitro} study", "in vitro study"),
        ("{{DFT}} study", "{DFT} study"),
        ("{{{DFT}}} study", "{DFT} study"),
        ("{{in vitro}}", "in vitro"),
        ("{a {b} c}", "a b c"),
        ("{a {B} c}", "{a {B} c}"),
        ("{{A} b}", "{{A} b}"),
        ("i{phone}", "iphone"),
        ("x{dft}Y", "{xdftY}"),
        ("f{}f", "f{}f"),
        # Groups with escaped braces are kept, because BibTeX counts every brace.
        ("Open interval {\\}a, b\\{} notation", "Open interval {\\}a, b\\{} notation"),
        ("{{\\{a\\}}} set", "{{\\{a\\}}} set"),
        ("{\\{x\\}} and {X}", "{\\{x\\}} and {X}"),
        # Unbalanced braces are left alone.
        ("{Unbalanced", "{Unbalanced"),
        ("Unbalanced}", "Unbalanced}"),
        ("a \\} {b} \\{", "a \\} {b} \\{"),
    ],
)
def test_brace_words(title: str, expected: str):
    assert brace_words(title) == expected
    # Idempotent
    assert brace_words(expected) == expected
    # BibTeX can read the result when it can read the input.
    if _bibtex_round_trip(title) == title:
        assert _bibtex_round_trip(expected) == expected


def test_normalize_braces_fields():
    fields = {
        "title": "{the} DFT method",
        "subtitle": "{a} DFT study",
        "maintitle": "{{Gaussian}} Methods",
        "eventtitleaddon": "{held} in Ghent",
        "journaltitle": "{the} DFT Journal",
        "journalsubtitle": "{the} DFT Letters",
        "note": "{the} DFT note",
    }
    entries = [BibtexEntry("article", "a", dict(fields))]
    normalize_braces(entries)
    assert entries[0].fields == fields | {
        "title": "the {DFT} method",
        "subtitle": "a {DFT} study",
        "maintitle": "{Gaussian} Methods",
        "eventtitleaddon": "held in Ghent",
    }


def _bibtex_round_trip(title: str) -> str | None:
    """Return the title as BibTeX reads it back in braces, or `None` when it cannot be read."""
    try:
        entries = parse_bibtex(f"@article{{x, title = {{{title}}}}}")
    except BibtexParseError:
        return None
    return entries[0].fields["title"] if len(entries) == 1 else None


@pytest.mark.parametrize(
    ("doi", "expected"),
    [
        ("10.1000/XYZ123", "10.1000/xyz123"),
        ("https://doi.org/10.1002%2Fabc", "10.1002/abc"),
        ("https://doi.org/10.1000/x%C3%A9y", "10.1000/x\u00e9y"),
        # Only a DOI with a prefix is percent-decoded, so a second run keeps the result.
        ("https://doi.org/10.1000/100%2541", "10.1000/100%41"),
        ("10.1000/100%41", "10.1000/100%41"),
        # Encoded braces are kept, because BibTeX cannot read an unbalanced brace.
        ("https://doi.org/10.1000/x%7Dy", "10.1000/x%7dy"),
        ("doi:10.1000/%7b%2F%7D", "10.1000/%7b/%7d"),
    ],
)
def test_normalize_doi(doi: str, expected: str):
    entries = [BibtexEntry("article", "x", {"doi": doi})]
    assert normalize_doi(entries)
    assert entries[0].fields["doi"] == expected
    # Idempotent
    assert normalize_doi(entries)
    assert entries[0].fields["doi"] == expected


@pytest.mark.parametrize("doi", ["", "  "])
def test_normalize_doi_empty(doi: str):
    entries = [BibtexEntry("article", "x", {"doi": doi})]
    assert normalize_doi(entries)
    assert entries[0].fields["doi"] == doi


@pytest.mark.parametrize(
    ("pages", "expected"),
    [
        # Ranges
        ("  1  - 77  ", "1--77"),
        ("4657\u20134663", "4657--4663"),
        ("123\u2014456", "123--456"),
        ("11 \u2212 13", "11--13"),
        ("12--15", "12--15"),
        ("12-12", "12--12"),
        ("012345-012350", "012345--012350"),
        ("9-0010", "9--0010"),
        ("S1-S12", "S1--S12"),
        ("S1\u2013S12", "S1--S12"),
        ("12\u00a0\u2013\u00a015", "12--15"),
        # The first number is larger.
        ("034101-1", "034101-1"),
        ("034101 - 1", "034101-1"),
        ("034101\u20141", "034101-1"),
        ("034101\u20131", "034101--1"),
        ("15--12", "15--12"),
        ("1234-56", "1234-56"),
        ("0010-9", "0010-9"),
        # Other values only lose their surrounding whitespace and en dashes.
        ("e2020-01", "e2020-01"),
        ("S-12", "S-12"),
        ("S1-A3", "S1-A3"),
        ("xi-xv", "xi-xv"),
        ("  123-  ", "123-"),
        ("1-2-3", "1-2-3"),
        ("034101-1--034101-8", "034101-1--034101-8"),
        ("12, 15\u201317", "12, 15--17"),
        ("pp. 12-15", "pp. 12-15"),
        ("S1=S3", "S1=S3"),
        ("pp.~12--15", "pp.~12--15"),
        ("\uff11\uff12-\uff11\uff15", "\uff11\uff12-\uff11\uff15"),
        ("    23409  ", "23409"),
        ("", ""),
        ("1" * 5000 + "-2", "1" * 5000 + "-2"),
    ],
)
def test_normalize_pages_value(pages: str, expected: str):
    assert normalize_pages_value(pages) == expected
    # Idempotent
    assert normalize_pages_value(expected) == expected


def test_sort_entries():
    # The entries are listed in the expected order, and shuffled before sorting.
    expected = [
        BibtexEntry("article", "noyear", {"author": "Zed, Z."}),
        BibtexEntry("article", "noauthor", {"title": "Zebra", "year": "2019"}),
        BibtexEntry("article", "editor", {"editor": "Adams, A.", "year": "2019"}),
        # The von part is ignored: Vos comes before Waals, but after van der Waals.
        BibtexEntry("article", "vos", {"author": "Vos, V.", "year": "2019"}),
        BibtexEntry(
            "article", "vonform1", {"author": "Johannes Diderik van der Waals", "year": "2019"}
        ),
        BibtexEntry(
            "article", "vonform2", {"author": "van der Waals, J. D. and Adams, A.", "year": "2020"}
        ),
        BibtexEntry("article", "accent", {"author": '{\\"O}zt{\\"u}rk, A.', "year": "2021"}),
        BibtexEntry("article", "plain", {"author": "Bert Ozturk", "year": "2021", "title": "Bar"}),
        BibtexEntry(
            "article", "smith2022a", {"author": "Smith, J.", "title": "{Ice}", "year": "2022"}
        ),
        BibtexEntry(
            "article", "smith2022", {"author": "Smith, J.", "title": "water", "year": "2022"}
        ),
        BibtexEntry(
            "article",
            "smithb",
            {"author": "Bob Smith and Alice Adams", "title": "Zinc", "year": "2022"},
        ),
    ]
    entries = [expected[i] for i in [5, 8, 0, 3, 10, 9, 1, 7, 4, 2, 6]]
    sort_entries(entries)
    assert [entry.key for entry in entries] == [entry.key for entry in expected]


def test_sort_entries_date():
    # The entries are listed in the expected order, and shuffled before sorting.
    expected = [
        BibtexEntry("article", "neither", {"author": "Adams, A."}),
        # A date without four leading digits counts as a missing year, also when year is set.
        BibtexEntry("article", "opendate", {"author": "Bell, B.", "date": "/2020", "year": "2020"}),
        BibtexEntry("article", "yearonly", {"author": "Adams, A.", "year": "2019"}),
        # The date takes precedence over the year.
        BibtexEntry("article", "both", {"author": "Bell, B.", "date": "2019-05", "year": "2021"}),
        BibtexEntry("article", "range", {"author": "Adams, A.", "date": "2020/2021"}),
        BibtexEntry("article", "dateonly", {"author": "Bell, B.", "date": "2020-05-12"}),
        BibtexEntry("article", "approx", {"author": "Cole, C.", "date": "2020~"}),
    ]
    entries = [expected[i] for i in [3, 6, 0, 5, 2, 4, 1]]
    sort_entries(entries)
    assert [entry.key for entry in entries] == [entry.key for entry in expected]


@pytest.mark.parametrize(
    ("keys", "message"),
    [
        (["smith2020", "jones2021"], ""),
        (["smith2020", "smith2020"], ""),
        (
            ["smith2020", "Smith2020", "smith2020"],
            "    👻 BibTeX entry keys that only differ by case: Smith2020 smith2020\n",
        ),
    ],
)
def test_case_consistent_keys(keys: list[str], message: str, capsys: pytest.CaptureFixture):
    entries = [BibtexEntry("article", key) for key in keys]
    assert case_consistent_keys(entries) == (message == "")
    assert capsys.readouterr().out == message


def test_check_duplicate_keys(capsys: pytest.CaptureFixture):
    entries = parse_bibtex("@misc{a}\n@misc{b}\n\n@misc{a,\n  title = {A}}\n")
    assert not check_duplicate_keys(entries)
    assert capsys.readouterr().out == "    ‼️ Duplicate BibTeX entries: a (line 1) and a (line 4)\n"


def test_merge_entries_by_doi(capsys: pytest.CaptureFixture):
    entries = [
        BibtexEntry("article", "a", {"doi": "10.1000/x", "title": "T"}, {"doi": 2, "title": 3}, 1),
        BibtexEntry("misc", "b", {"doi": "10.1000/x", "year": "2020"}, {"doi": 6, "year": 7}, 5),
        BibtexEntry("article", "c", {"title": "U"}, line=9),
    ]
    assert merge_entries(entries, "doi", get_doi)
    assert entries == [
        BibtexEntry("article", "a", {"doi": "10.1000/x", "title": "T", "year": "2020"}),
        BibtexEntry("article", "c", {"title": "U"}),
    ]
    assert entries[0].lines == {"doi": 2, "title": 3, "year": 7}
    assert capsys.readouterr().out == (
        "    😭 Same doi=10.1000/x, different entry type in b (line 5) and a (line 1):\n"
        "        misc\n"
        "        article\n"
        "    🔗 Merged entries with same doi = 10.1000/x\n"
        "    👽 Cannot merge entry without doi: c (line 9)\n"
    )


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ("- sort\n", "Expecting a mapping at the top level of .*sanitize_bibtex.yaml', got list."),
        ("duplicate_id: merge\n", r"extra fields found \(duplicate_id\)"),
        ("root: .\n", r"extra fields found \(root\)"),
        ("duplicate_key: maybe\n", "invalid value for type, expected DuplicatePolicy"),
        ("sort: true\nsort: false\n", "found duplicate key 'sort'"),
        ("drop_entry_types: misc\n", r"expected a list, got 'misc'\) @ .*\.drop_entry_types"),
        ("normalize_doi: 'false'\n", r"expected true or false, got 'false'\) @ .*\.normalize_doi"),
        (
            "entry_policies:\n  Article: {}\n  article: {}\n",
            r"Entry policy 'article' is given twice, ignoring case",
        ),
        (
            "entry_policies:\n  article:\n    Title: must\n    title: may\n",
            r"Field 'title' of entry policy 'article' is given twice, ignoring case",
        ),
        (
            'custom_abbreviations:\n  Zeitschrift f{\\"u}r Physik: Z. Phys.\n',
            r"Custom abbreviation .* contains a LaTeX command other than \\&",
        ),
        (
            'custom_abbreviations:\n  Physik: Z. f{\\"u}r Phys.\n',
            r"Custom abbreviation .* contains a LaTeX command other than \\&",
        ),
        (
            "custom_abbreviations:\n  A & B: A B\n  A \\& {B}: A. B.\n",
            r"Custom abbreviation 'A \\\\& {B}' is given twice in plain text",
        ),
    ],
)
def test_main_invalid_config(
    path_tmp: Path, capsys: pytest.CaptureFixture, config: str, message: str
):
    Path("tests/sanitize_bibtex/minimal/input.bib").copy(path_tmp / "input.bib")
    path_config = path_tmp / "sanitize_bibtex.yaml"
    path_config.write_text(config, encoding="utf-8")
    with raises_reported_error(capsys, "sr-sanitize-bibtex", message):
        sanitize_bibtex_main(
            [path_tmp / "input.bib", path_tmp / "out.bib", "--config", path_config]
        )
    assert not (path_tmp / "out.bib").exists()


def test_main_check(path_tmp: Path, capsys: pytest.CaptureFixture):
    """Without `--fix` and `dest`, the BibTeX file is only checked."""
    path_bib = path_tmp / "input.bib"
    Path("tests/sanitize_bibtex/minimal/input.bib").copy(path_bib)
    original = path_bib.read_bytes()
    args = [path_bib, "--config", "tests/sanitize_bibtex/minimal/sanitize_bibtex.yaml"]
    assert sanitize_bibtex_main(args) == 1
    assert path_bib.read_bytes() == original
    assert f"🔧 A cleanup is needed: {path_bib}" in capsys.readouterr().out


def test_main_fix(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_bib = path_tmp / "input.bib"
    Path("tests/sanitize_bibtex/minimal/input.bib").copy(path_bib)
    args = [path_bib, "--config", "tests/sanitize_bibtex/minimal/sanitize_bibtex.yaml"]
    assert sanitize_bibtex_main([*args, "--fix"]) == 1
    expected = Path("tests/sanitize_bibtex/minimal/expected.bib").read_text(encoding="utf-8")
    assert path_bib.read_text(encoding="utf-8") == expected
    capsys.readouterr()

    # Once fixed, both a check and a second fix succeed.
    assert sanitize_bibtex_main(args) == 0
    assert f"😀 No cleanup needed: {path_bib}" in capsys.readouterr().out
    assert sanitize_bibtex_main([*args, "--fix"]) == 0
    assert path_bib.read_text(encoding="utf-8") == expected


def test_main_check_line_endings(path_tmp: Path):
    """A file that differs from the cleaned one only in its line endings needs a cleanup."""
    path_bib = path_tmp / "input.bib"
    path_bib.write_bytes(
        Path("tests/sanitize_bibtex/minimal/expected.bib").read_bytes().replace(b"\n", b"\r\n")
    )
    args = [path_bib, "--config", "tests/sanitize_bibtex/minimal/sanitize_bibtex.yaml"]
    with contextlib.redirect_stdout(io.StringIO()):
        assert sanitize_bibtex_main(args) == 1
        assert sanitize_bibtex_main([*args, "--fix"]) == 1
        assert sanitize_bibtex_main(args) == 0


@pytest.mark.parametrize("fix", [False, True])
def test_main_broken(path_tmp: Path, capsys: pytest.CaptureFixture, fix: bool):
    """Problems that must be fixed by hand leave the BibTeX file unchanged."""
    path_bib = path_tmp / "input.bib"
    path_bib.write_text(
        "@article{a,\n  author = {Doe, J.},\n  title = {T},\n"
        "  journal = {J Chem Theory Comput},\n  year = {2020},\n}\n",
        encoding="utf-8",
    )
    original = path_bib.read_bytes()
    path_config = path_tmp / "sanitize_bibtex.yaml"
    path_config.write_text("abbreviate_journals: true\n", encoding="utf-8")
    args = [path_bib, "--config", path_config]
    if fix:
        args.append("--fix")
    assert sanitize_bibtex_main(args) == 2
    assert path_bib.read_bytes() == original
    assert "💥 Broken bibliography" in capsys.readouterr().out


def test_main_parse_error(path_tmp: Path, capsys: pytest.CaptureFixture):
    Path("tests/bibtex_parser/wrong/missing_comma.bib").copy(path_tmp / "input.bib")
    with raises_reported_error(capsys, "sr-sanitize-bibtex", "Unexpected"):
        sanitize_bibtex_main([path_tmp / "input.bib", path_tmp / "out.bib"])
    assert not (path_tmp / "out.bib").exists()


def test_parse_aux_nested(path_tmp: Path, monkeypatch: pytest.MonkeyPatch):
    amended = []
    monkeypatch.setattr(
        "stepup.report.sanitize_bibtex.amend", lambda *, inp: amended.append(Path(inp))
    )
    path_sub = path_tmp / "sub"
    (path_sub / "chap").makedirs()
    # The paths in all aux files are relative to the directory of the main aux file.
    (path_sub / "main.aux").write_text(
        "\\relax\n\\citation{a,b}\n\\@input{chap/one.aux}\n\\citation{c}\n",
        encoding="utf-8",
    )
    # A cycle back to the main aux file is not followed.
    (path_sub / "chap/one.aux").write_text(
        "\\citation{d}\n\\@input{chap/two.aux}\n\\@input{main.aux}\n", encoding="utf-8"
    )
    (path_sub / "chap/two.aux").write_text(
        "\\citation{a}\n\\@input{chap/one.aux}\n", encoding="utf-8"
    )
    assert parse_aux(path_sub / "main.aux") == ["a", "b", "d", "a", "c"]
    assert amended == [path_sub / "chap/one.aux", path_sub / "chap/two.aux"]


def test_citation_readers():
    """Every extension accepted by the API function and the command has a reader."""
    assert set(CITATION_READERS) == set(CITATION_EXTENSIONS)


def test_main_missing_nested_aux(path_tmp: Path, capsys: pytest.CaptureFixture):
    Path("tests/sanitize_bibtex/minimal/input.bib").copy(path_tmp / "input.bib")
    path_aux = path_tmp / "document.aux"
    path_aux.write_text("\\citation{foo}\n\\@input{chapter.aux}\n", encoding="utf-8")
    with raises_reported_error(
        capsys, "sr-sanitize-bibtex", r"loads .*/chapter\.aux, which is missing\."
    ):
        sanitize_bibtex_main([path_tmp / "input.bib", path_tmp / "out.bib", "--cites", path_aux])
    assert not (path_tmp / "out.bib").exists()


def test_tutorial_config(path_tmp: Path):
    text = Path("docs/tutorials/sanitize_bibtex.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(.*?)```", text, re.DOTALL).group(1)
    path_config = path_tmp / "sanitize_bibtex.yaml"
    path_config.write_text(block, encoding="utf-8")
    config = SanitizeBibtexConfig.from_file(path_config)
    assert config.duplicate_key.value == "merge"


def test_main_not_utf8(path_tmp: Path, capsys: pytest.CaptureFixture):
    (path_tmp / "input.bib").write_bytes(b"@misc{key,\n  title = {Caf\xe9},\n}\n")
    message = r"'.*/input\.bib' is not valid UTF-8: the byte 0xe9 on line 2, column 15"
    with raises_reported_error(capsys, "sr-sanitize-bibtex", message):
        sanitize_bibtex_main([path_tmp / "input.bib", path_tmp / "out.bib"])
    assert not (path_tmp / "out.bib").exists()


def test_main_config_not_utf8(path_tmp: Path, capsys: pytest.CaptureFixture):
    Path("tests/sanitize_bibtex/minimal/input.bib").copy(path_tmp / "input.bib")
    path_config = path_tmp / "sanitize_bibtex.yaml"
    path_config.write_bytes(b"# Caf\xe9\n")
    message = r"'.*/sanitize_bibtex\.yaml' is not valid UTF-8: the byte 0xe9 on line 1, column 6"
    with raises_reported_error(capsys, "sr-sanitize-bibtex", message):
        sanitize_bibtex_main(
            [path_tmp / "input.bib", path_tmp / "out.bib", "--config", path_config]
        )
    assert not (path_tmp / "out.bib").exists()


def test_parse_aux_not_utf8(path_tmp: Path):
    """Only the citations matter, so invalid bytes elsewhere in an aux file are ignored."""
    path_aux = path_tmp / "main.aux"
    path_aux.write_bytes(
        b"\\relax\n\\citation{a}\n\\@writefile{toc}{\\contentsline{section}{Caf\xe9}{1}}\n"
        b"\\citation{b}\n"
    )
    assert parse_aux(path_aux) == ["a", "b"]


@pytest.mark.parametrize(
    ("journal", "custom", "expected", "message"),
    [
        # pyiso4 0.1.6 raises an IndexError on this name.
        (
            "Statistical Model",
            {},
            "Statistical Model",
            "    🤕 Journal of a not abbreviated, "
            "pyiso4 failed with IndexError('string index out of range'): Statistical Model\n",
        ),
        # Full titles with words that resemble abbreviations.
        ("Metal Ions", {}, "Met. Ions", "    📓 Metal Ions -> Met. Ions\n"),
        ("Lab on a Chip", {}, "Lab Chip", "    📓 Lab on a Chip -> Lab Chip\n"),
        ("Res Publica", {}, "Res Publica", ""),
        ("Annals Of Physics", {}, "Ann. Phys.", "    📓 Annals Of Physics -> Ann. Phys.\n"),
        # A dropped section letter is reported.
        (
            "Physica A Statistical Mechanics and its Applications",
            {},
            "Phys. Stat. Mech. Appl.",
            "    ⚠️ pyiso4 dropped A from the journal of a: "
            "Physica A Statistical Mechanics and its Applications\n"
            "       Add a custom abbreviation if the dropped words are needed.\n"
            "    📓 Physica A Statistical Mechanics and its Applications -> "
            "Phys. Stat. Mech. Appl.\n",
        ),
        # A correction of the result of pyiso4 silences the warning.
        (
            "Physical Review E",
            {"Phys. Rev.": "Phys. Rev. E"},
            "Phys. Rev. E",
            "    📓 Physical Review E -> Phys. Rev. E\n",
        ),
        # Names that are keys or values of the custom abbreviations are not checked.
        ("J Chem Theory Comput", {"J Chem Theory Comput": "J Chem Theory Comput"}, None, ""),
        (
            "Angew Chem Int Ed",
            {"Angewandte Chemie International Edition": "Angew Chem Int Ed"},
            None,
            "",
        ),
        ("A & B Lett", {"Letters on A & B": "A & B Lett"}, "A \\& B Lett", ""),
    ],
)
def test_abbreviate_journal_iso(
    capsys: pytest.CaptureFixture,
    journal: str,
    custom: dict[str, str],
    expected: str | None,
    message: str,
):
    entries = [BibtexEntry("article", "a", {"journal": journal})]
    assert abbreviate_journal_iso(entries, custom)
    assert entries[0].fields["journal"] == (journal if expected is None else expected)
    assert capsys.readouterr().out == message


@pytest.mark.parametrize("field", ["journal", "journaltitle"])
@pytest.mark.parametrize(
    "journal", ["J Chem Theory Comput", "Angew Chem Int Ed", "J Phys: Condens Matter"]
)
def test_abbreviate_journal_iso_unperioded(capsys: pytest.CaptureFixture, journal: str, field: str):
    entries = [BibtexEntry("article", "a", {field: journal})]
    assert not abbreviate_journal_iso(entries, {})
    assert entries[0].fields[field] == journal
    assert capsys.readouterr().out == (
        f"    ❌ Journal of a looks like an abbreviation without periods: {journal}\n"
        "       Write it with periods, or add it to custom_abbreviations.\n"
    )


def test_abbreviate_journal_iso_biblatex(capsys: pytest.CaptureFixture):
    fields = {
        "journaltitle": "Journal of Chemical Physics",
        "journalsubtitle": "Theory and Computation",
        "shortjournal": "JCP",
    }
    entries = [BibtexEntry("article", "a", dict(fields))]
    assert abbreviate_journal_iso(entries, {})
    assert entries[0].fields == fields | {"journaltitle": "J. Chem. Phys."}
    assert capsys.readouterr().out == "    📓 Journal of Chemical Physics -> J. Chem. Phys.\n"


def test_main_unperioded_journal(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_bib = path_tmp / "input.bib"
    path_bib.write_text(
        "@article{a,\n  author = {Doe, J.},\n  title = {T},\n"
        "  journal = {J Chem Theory Comput},\n  year = {2020},\n}\n",
        encoding="utf-8",
    )
    path_config = path_tmp / "sanitize_bibtex.yaml"
    path_config.write_text("abbreviate_journals: true\n", encoding="utf-8")
    args = [path_bib, path_tmp / "out.bib", "--config", path_config]
    assert sanitize_bibtex_main(args) == 2
    assert "looks like an abbreviation without periods: J Chem Theory Comput" in (
        capsys.readouterr().out
    )
    assert not (path_tmp / "out.bib").exists()

    # A custom abbreviation that maps the name to itself silences the error.
    path_config.write_text(
        "abbreviate_journals: true\ncustom_abbreviations:\n"
        "  J Chem Theory Comput: J Chem Theory Comput\n",
        encoding="utf-8",
    )
    assert sanitize_bibtex_main(args) == 0
    assert "J Chem Theory Comput" in (path_tmp / "out.bib").read_text(encoding="utf-8")
