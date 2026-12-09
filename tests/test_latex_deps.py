# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.latex_deps."""

import pytest

from stepup.core.path import Path
from stepup.report.latex_deps import find_latex_roots, scan_latex_deps, strip_latex_comment

SCAN_LATEX_DEPS_EXAMPLE = r"""
%REPREP vol volatile.txt
\input{foo.tex}
%\includegraphics{not.pdf}
\includegraphics{figure}
\includegraphics{\thepage.png} %REPREP ignore
\includegraphics
{plot.pdf}
\input{
    % comments before
    results/info.tex
    % comments after
}
\input  {
    % comment 1
    this
    % comment 2 }
    also
    % comment 3 {
    works % comment 4
    % comment 5 }
}
%REPREP inp implicit.txt
%\input{bar.tex}
\bibliography {references}
%\bibliography{old}
\bibliography {
    extra}
\import  {sub  % poor formatting
}    {inc.tex
}
\includepdf[pages=-]{somepages.pdf}
%import{sub}{ex.tex}
%REPREP out sideffect.txt
"""


def test_scan_latex_deps(monkeypatch, path_tmp):
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(SCAN_LATEX_DEPS_EXAMPLE)
    inp, bib, out, vol = scan_latex_deps("main.tex", "./", do_amend=False)
    inp_ref = {
        "foo.tex",
        "results/info.tex",
        "this also works.tex",
        "figure.pdf",
        "plot.pdf",
        "implicit.txt",
        "sub/inc.tex",
        "somepages.pdf",
    }
    assert set(inp) == inp_ref
    bib_ref = {"references.bib", "extra.bib"}
    assert set(bib) == bib_ref
    assert out == ["sideffect.txt"]
    assert vol == ["volatile.txt"]


@pytest.mark.parametrize(
    "source",
    [
        r"\bibliography{a,b}",
        r"\bibliography{ a , b }",
        "\\bibliography{a,\n  b,}",
    ],
)
def test_scan_latex_deps_bibliography_list(monkeypatch, path_tmp, source):
    """Several BibTeX databases in one `\\bibliography` are separate dependencies."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(source + "\n")
    _, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert bib == ["a.bib", "b.bib"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("refs", "refs.bib"),
        ("refs.v2", "refs.v2.bib"),
        ("refs.bib", "refs.bib"),
        ("refs.BIB", "refs.BIB.bib"),
        ("sub.d/refs", "sub.d/refs.bib"),
    ],
)
def test_scan_latex_deps_bibliography_extension(monkeypatch, path_tmp, name, expected):
    """As in BibTeX, `.bib` is appended unless the name already ends with it."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"\\bibliography{{{name}}}\n")
    _, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert bib == [expected]


def test_scan_latex_deps_amend_suffix_any_case(monkeypatch, path_tmp):
    """A LaTeX source with the extension `.tex` in any case is amended as an input."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\input{Chapter.TEX}\n\\includegraphics{plot.pdf}\n")
    with open("Chapter.TEX", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Text\n")
    amended = []
    monkeypatch.setattr("stepup.report.latex_deps.amend", lambda **kwargs: amended.append(kwargs))
    inp, _, _, _ = scan_latex_deps("main.tex", "./")
    assert inp == ["Chapter.TEX", "plot.pdf"]
    assert amended[-1] == {"inp": ["Chapter.TEX"]}


def test_scan_latex_deps_written_files(monkeypatch, path_tmp):
    """Files declared with `%REPREP out` or `vol` are neither inputs nor BibTeX databases."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            "%REPREP vol gen.tex\n%REPREP out gen.bib\n%REPREP out fig.pdf\n"
            "\\input{gen}\n\\includegraphics{fig.pdf}\n\\includegraphics{photo.png}\n"
            "\\bibliography{gen,refs}\n"
        )
    amended = []
    monkeypatch.setattr("stepup.report.latex_deps.amend", lambda **kwargs: amended.append(kwargs))
    inp, bib, out, vol = scan_latex_deps("main.tex", "./")
    assert inp == ["photo.png"]
    assert bib == ["refs.bib"]
    assert out == ["fig.pdf", "gen.bib"]
    assert vol == ["gen.tex"]
    assert amended[-1] == {"inp": []}


@pytest.mark.parametrize(
    ("line", "result"),
    [
        ("no comment\n", "no comment\n"),
        (r"\input{last}", r"\input{last}"),
        ("text % comment\n", "text "),
        ("% whole line\n", ""),
        (r"50\% of \input{esc}", r"50\% of \input{esc}"),
        (r"50\% of % comment", r"50\% of "),
        (r"line break\\% comment", r"line break\\"),
        (r"escaped\\\% percent", r"escaped\\\% percent"),
        ("", ""),
    ],
)
def test_strip_latex_comment(line: str, result: str):
    assert strip_latex_comment(line) == result


def test_scan_latex_deps_escaped_percent(monkeypatch, path_tmp):
    """An escaped percent sign does not start a comment."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("50\\% of the cases \\input{esc}\n")
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["esc.tex"]


def test_scan_latex_deps_no_final_newline(monkeypatch, path_tmp):
    """The last line of a source without a final newline is scanned completely."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Text\n\\includegraphics{gen.pdf}")
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["gen.pdf"]


def test_scan_latex_deps_include(monkeypatch, path_tmp):
    """Files included with `\\include` are scanned recursively, like `\\input`."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\includeonly{ch1}\n\\include{ch1}\n\\include { ch2.tex }\n")
    with open("ch1.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\includegraphics{fig}\n\\bibliography{refs}\n")
    inp, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["ch1.tex", "ch2.tex", "fig.pdf"]
    assert bib == ["refs.bib"]


def test_scan_latex_deps_include_dot(monkeypatch, path_tmp):
    """`\\include` appends `.tex` even when the name contains a dot, unlike `\\input`."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\include{ch.v2}\n\\input{data.v2}\n")
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["ch.v2.tex", "data.v2"]


def _write_files(files: dict[str, str]):
    for path, text in files.items():
        Path(path).parent.normpath().makedirs_p()
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


SUBFILE_PROJECT = {
    "main.tex": (
        "\\documentclass{article}\n"
        "\\input{pre}\n"
        "\\usepackage{subfiles}\n"
        "%REPREP inp main-preamble.txt\n"
        "\\begin{document}\n"
        "\\subfile{chap/ch1}\n"
        "\\subfileinclude { chap/ch2.v2 }\n"
        "%REPREP out main-body.txt\n"
        "\\includegraphics{main-fig}\n"
        "\\end{document}\n"
    ),
    "pre.tex": "\\usepackage{graphicx}\n",
    "chap/ch1.tex": (
        "% The preamble of a subfile is skipped in the main document.\n"
        "\\documentclass[../main.tex]{subfiles}\n"
        "\\input{ch1-preamble}\n"
        "%REPREP out ch1-preamble.txt\n"
        "\\begin{document}\n"
        "\\input{sec}\n"
        "\\includegraphics{fig}\n"
        "\\subfile{sub/deep}\n"
        "%REPREP inp ch1-body.txt\n"
        "\\end{document}\n"
        "\\input{ch1-after}\n"
    ),
    "chap/ch2.v2.tex": (
        "\\documentclass[../main]{subfiles}\n\\begin{document}\nText\n\\end{document}\n"
    ),
    "chap/sec.tex": "\\includegraphics{sec-fig}\n",
    "chap/sub/deep.tex": "\\includegraphics{deep-fig}\n",
}


def test_scan_latex_deps_subfile(monkeypatch, path_tmp):
    """Subfiles are scanned relative to their own directory, without their preamble."""
    monkeypatch.chdir(path_tmp)
    _write_files(SUBFILE_PROJECT)
    inp, _, out, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == [
        "chap/ch1-body.txt",
        "chap/ch1.tex",
        "chap/ch2.v2.tex",
        "chap/fig.pdf",
        "chap/sec-fig.pdf",
        "chap/sec.tex",
        "chap/sub/deep-fig.pdf",
        "chap/sub/deep.tex",
        "main-fig.pdf",
        "main-preamble.txt",
        "pre.tex",
    ]
    assert out == ["main-body.txt"]


def test_scan_latex_deps_subfile_standalone(monkeypatch, path_tmp):
    """A subfile compiled on its own depends on the preamble of the main file."""
    monkeypatch.chdir(path_tmp)
    _write_files(SUBFILE_PROJECT)
    inp, _, out, _ = scan_latex_deps("chap/ch1.tex", do_amend=False)
    assert inp == [
        "chap/ch1-after.tex",
        "chap/ch1-body.txt",
        "chap/ch1-preamble.tex",
        "chap/fig.pdf",
        "chap/sec-fig.pdf",
        "chap/sec.tex",
        "chap/sub/deep-fig.pdf",
        "chap/sub/deep.tex",
        "main-preamble.txt",
        "main.tex",
        "pre.tex",
    ]
    assert out == ["chap/ch1-preamble.txt"]


def test_scan_latex_deps_subfile_without_documentclass(monkeypatch, path_tmp):
    """A subfile without `\\documentclass` is scanned completely, as LaTeX reads it."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\subfile{part}\n", "part.tex": "\\input{a}\n\\input{b}\n"})
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["a.tex", "b.tex", "part.tex"]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (r"\import{sub/}{a}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\import*{sub/}{a}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subimport{sub}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subimport * { sub/ } { a }", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\inputfrom{sub/}{a}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subinputfrom{sub/}{a}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\includefrom{sub/}{a}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subincludefrom{sub/}{a.v2}", ["sub/a.v2.tex", "sub/fig2.pdf"]),
        (r"\subinputfrom{sub/}{a.v2}", ["sub/a.v2"]),
        (r"\import{sub/}{deeper/b}", ["sub/deeper/b.tex", "sub/fig.pdf"]),
    ],
)
def test_scan_latex_deps_import_commands(monkeypatch, path_tmp, source: str, expected: list[str]):
    """The commands of the `import` package change the root directory of the included file."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": f"{source}\n",
            "sub/a.tex": "\\includegraphics{fig}\n",
            "sub/a.v2.tex": "\\includegraphics{fig2}\n",
            # Paths in a file imported from a subdirectory remain relative to the import directory.
            "sub/deeper/b.tex": "\\includegraphics{fig}\n",
        }
    )
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == expected


def test_scan_latex_deps_nested_import(monkeypatch, path_tmp):
    """Commands of the `import` package in an imported file are relative to its root directory."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\import{a/}{outer}\n",
            "a/outer.tex": (
                "\\import{b/}{x}\n\\subimport{c/}{y}\n\\input{z}\n\\subfile{d/s}\n"
                "\\includegraphics{outer-fig}\n"
            ),
            "a/b/x.tex": "\\includegraphics{x-fig}\n",
            "a/c/y.tex": "\\input{w}\n\\subimport{e/}{v}\n",
            "a/c/e/v.tex": "\\includegraphics{v-fig}\n",
            "a/d/s.tex": "\\includegraphics{s-fig}\n",
        }
    )
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == [
        "a/b/x-fig.pdf",
        "a/b/x.tex",
        "a/c/e/v-fig.pdf",
        "a/c/e/v.tex",
        "a/c/w.tex",
        "a/c/y.tex",
        "a/d/s-fig.pdf",
        "a/d/s.tex",
        "a/outer-fig.pdf",
        "a/outer.tex",
        "a/z.tex",
    ]


BIBLIOGRAPHY_ROOT_CASES = [
    # Without the `subfiles` package, BibTeX reads the files relative to the main file.
    ("\\import{chap/}{ch}\n", "refs.bib"),
    ("\\subimport{chap/}{ch}\n", "refs.bib"),
    ("\\input{chap/ch}\n", "refs.bib"),
    ("%\\usepackage{subfiles}\n\\subimport{chap/}{ch}\n", "refs.bib"),
    # The `subfiles` package makes them relative to the root directory of the source.
    ("\\usepackage{subfiles}\n\\subimport{chap/}{ch}\n", "chap/refs.bib"),
    ("\\usepackage[x]{ import , subfiles }\n\\import{chap/}{ch}\n", "chap/refs.bib"),
    ("\\input{pre}\n\\subimport{chap/}{ch}\n", "chap/refs.bib"),
    ("\\subfile{chap/ch}\n", "chap/refs.bib"),
    ("\\usepackage{subfiles}\n\\input{chap/ch}\n", "refs.bib"),
]


@pytest.mark.parametrize(("main", "expected"), BIBLIOGRAPHY_ROOT_CASES)
def test_scan_latex_deps_bibliography_root(monkeypatch, path_tmp, main: str, expected: str):
    """The files of `\\bibliography` follow the import directory only with `subfiles`."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": main,
            "pre.tex": "\\RequirePackage{subfiles}\n",
            "chap/ch.tex": "\\bibliography{refs}\n",
        }
    )
    _, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert bib == [expected]


def test_scan_latex_deps_bibliography_subfile_standalone(monkeypatch, path_tmp):
    """In a subfile compiled on its own, the files of `\\bibliography` follow its own directory."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\documentclass{article}\n\\usepackage{subfiles}\n"
                "\\begin{document}\n\\subfile{chap/ch}\n\\end{document}\n"
            ),
            "chap/ch.tex": (
                "\\documentclass[../main]{subfiles}\n\\begin{document}\n"
                "\\bibliography{refs}\n\\subimport{sec/}{s}\n\\end{document}\n"
            ),
            "chap/sec/s.tex": "\\bibliography{other}\n",
        }
    )
    _, bib, _, _ = scan_latex_deps("chap/ch.tex", do_amend=False)
    assert bib == ["chap/refs.bib", "chap/sec/other.bib"]


def test_find_latex_roots(monkeypatch, path_tmp):
    """Each source, including a missing one, is given the root directory of the first inclusion."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\import{a/}{outer}\n\\input{a/c/y}\n",
            "a/outer.tex": "\\subimport{c/}{y}\n\\input{z}\n\\subimport{e/}{missing}\n",
            "a/c/y.tex": "\\input{w}\n",
        }
    )
    assert find_latex_roots(Path("./main.tex")) == {
        "main.tex": ".",
        "a/outer.tex": "a",
        "a/c/y.tex": "a/c",
        "a/c/w.tex": "a/c",
        "a/z.tex": "a",
        "a/e/missing.tex": "a/e",
        # Read through the second inclusion of `a/c/y.tex`, which has another root directory.
        "w.tex": ".",
    }


@pytest.mark.parametrize(
    "source",
    [
        r"\inputfromx{a}{b}",
        r"\importfile{a}{b}",
        r"\import{only-one}",
        r"\input@path{a}",
        r"\includeonly{a}",
        r"\subfiles{a}",
    ],
)
def test_scan_latex_deps_not_an_inclusion(monkeypatch, path_tmp, source: str):
    """Commands whose name only starts like an inclusion command are not inclusions."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"{source}\n"})
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == []


def test_scan_latex_deps_quoted(monkeypatch, path_tmp):
    """Quotes in file names are removed, as LaTeX does, also before `\\include` appends `.tex`."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                '\\input{"my chapters/ch"}\n'
                '\\include{"ch two.tex"}\n'
                '\\subimport{"sub dir/"}{"a b"}\n'
                '\\includegraphics{"my photo".png}\n'
                '\\bibliography{"my refs"}\n'
            ),
            "my chapters/ch.tex": '\\includegraphics{"fig one.png"}\n',
            "sub dir/a b.tex": "\\input{inner}\n",
        }
    )
    inp, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == [
        "ch two.tex",
        "fig one.png",
        "my chapters/ch.tex",
        "my photo.png",
        "sub dir/a b.tex",
        "sub dir/inner.tex",
    ]
    assert bib == ["my refs.bib"]


@pytest.mark.parametrize(
    "source",
    [
        r"\input{\chapdir/intro}",
        r"\include{\jobname-appendix}",
        r"\subimport{\chapdir/}{intro}",
        r"\subfile{\chapdir/intro}",
        r"\includegraphics{\figdir/photo.png}",
        r"\includegraphics[width=1cm]{\thepage}",
        r"\includepdf{\pdfname}",
        r"\verbatiminput{\listing}",
        r"\bibliography{\jobname}",
        r"\newcommand{\fig}[1]{\includegraphics[width=5cm]{figures/#1}}",
        r"\newcommand{\chap}[1]{\input{chapters/#1}}",
        r"\newcommand{\chap}[1]{\subimport{#1/}{intro}}",
        r"\newcommand{\outer}{\newcommand{\inner}[1]{\input{##1}}}",
        "\\documentclass[\\main]{subfiles}\n\\begin{document}\n\\end{document}",
    ],
)
def test_scan_latex_deps_macro(monkeypatch, path_tmp, source: str):
    """File names with a macro or a macro parameter are not resolved, nor taken literally."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"{source}\n"})
    inp, bib, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == []
    assert bib == []


def test_scan_latex_deps_subfix(monkeypatch, path_tmp):
    """The path in `\\subfix` is relative to the directory of the subfile."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\begin{document}\n\\subfile{chap/ch1}\n\\end{document}\n",
            "chap/ch1.tex": (
                "\\documentclass[../main]{subfiles}\n"
                "\\begin{document}\n"
                "\\includegraphics{\\subfix{fig}}\n"
                "\\includegraphics[width=1cm]{\\subfix {fig.png}}\n"
                "\\verbatiminput{\\subfix{code.py}}\n"
                "\\end{document}\n"
            ),
        }
    )
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["chap/ch1.tex", "chap/code.py", "chap/fig.pdf", "chap/fig.png"]


def test_scan_latex_deps_braces_in_argument(monkeypatch, path_tmp):
    """Braces that protect a dot in a file name are removed after the extension is known."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\includegraphics{{fig.v2}.png}\n\\includepdf{{doc.v1}.pdf}\n"})
    inp, _, _, _ = scan_latex_deps("main.tex", "./", do_amend=False)
    assert inp == ["doc.v1.pdf", "fig.v2.png"]
