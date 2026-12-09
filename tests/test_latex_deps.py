# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.latex_deps."""

import re

import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.latex_deps import LatexLexer, find_latex_roots, scan_latex_deps

SCAN_LATEX_DEPS_EXAMPLE = r"""
%STEPUP vol volatile.txt
\input{foo.tex}
%\includegraphics{not.pdf}
\includegraphics{figure.pdf}
\includegraphics{\thepage.png} %STEPUP ignore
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
    works.tex % comment 4
    % comment 5 }
}
%STEPUP inp implicit.txt
%\input{bar.tex}
\bibliography {references.bib}
%\bibliography{old.bib}
\bibliography {
    extra.bib}
\import  {sub  % poor formatting
}    {inc.tex
}
\includepdf[pages=-]{somepages.pdf}
%import{sub}{ex.tex}
%STEPUP out sideffect.txt
"""


def test_scan_latex_deps(monkeypatch, path_tmp):
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(SCAN_LATEX_DEPS_EXAMPLE)
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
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
    assert set(deps.inp) == inp_ref
    bib_ref = {"references.bib", "extra.bib"}
    assert set(deps.bib) == bib_ref
    assert deps.out == ("sideffect.txt",)
    assert deps.vol == ("volatile.txt",)


@pytest.mark.parametrize(
    "source",
    [
        r"\bibliography{a.bib,b.bib}",
        r"\bibliography{ a.bib , b.bib }",
        "\\bibliography{a.bib,\n  b.bib,}",
    ],
)
def test_scan_latex_deps_bibliography_list(monkeypatch, path_tmp, source):
    r"""Several BibTeX databases in one `\bibliography` are separate dependencies."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(source + "\n")
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.bib == ("a.bib", "b.bib")


@pytest.mark.parametrize("name", ["refs.bib", "refs", "refs.v2", "refs.BIB", "sub.d/refs"])
def test_scan_latex_deps_bibliography_extension(monkeypatch, path_tmp, name):
    r"""The files of `\bibliography` are taken as written, without appending `.bib`."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"\\bibliography{{{name}}}\n")
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.bib == (name,)


def test_scan_latex_deps_amend_suffix_any_case(monkeypatch, path_tmp):
    """A LaTeX source with the extension `.tex` in any case is amended as an input."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\input{Chapter.TEX}\n\\includegraphics{plot.pdf}\n")
    with open("Chapter.TEX", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Text\n")
    amended = []
    monkeypatch.setattr("stepup.report.latex_deps.amend", lambda **kwargs: amended.append(kwargs))
    deps = scan_latex_deps("main.tex", "./")
    assert deps.inp == ("Chapter.TEX", "plot.pdf")
    assert amended[-1] == {"inp": ["Chapter.TEX"]}


def test_scan_latex_deps_written_files(monkeypatch, path_tmp):
    """Files declared with `%STEPUP out` or `vol` are neither inputs nor BibTeX databases."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            "%STEPUP vol gen.tex\n%STEPUP out gen.bib\n%STEPUP out fig.pdf\n"
            "\\input{gen.tex}\n\\includegraphics{fig.pdf}\n\\includegraphics{photo.png}\n"
            "\\bibliography{gen.bib,refs.bib}\n"
        )
    amended = []
    monkeypatch.setattr("stepup.report.latex_deps.amend", lambda **kwargs: amended.append(kwargs))
    deps = scan_latex_deps("main.tex", "./")
    assert deps.inp == ("photo.png",)
    assert deps.bib == ("refs.bib",)
    assert deps.out == ("fig.pdf", "gen.bib")
    assert deps.vol == ("gen.tex",)
    assert amended[-1] == {"inp": []}


def _live_code(lines: list[str], environments: frozenset[str] | None = None) -> list[str]:
    """Return the live code of each line, with the parts of a line separated by `|`."""
    lexer = LatexLexer() if environments is None else LatexLexer(environments)
    return ["|".join(line[start:stop] for start, stop in lexer.live_spans(line)) for line in lines]


@pytest.mark.parametrize(
    ("line", "result"),
    [
        ("no comment", "no comment"),
        (r"\input{last.tex}", r"\input{last.tex}"),
        ("text % comment", "text "),
        ("% whole line", ""),
        (r"50\% of \input{esc.tex}", r"50\% of \input{esc.tex}"),
        (r"50\% of % comment", r"50\% of "),
        (r"line break\\% comment", r"line break\\"),
        (r"escaped\\\% percent", r"escaped\\\% percent"),
        ("", ""),
    ],
)
def test_lexer_comment(line: str, result: str):
    assert _live_code([line]) == [result]


@pytest.mark.parametrize(
    ("line", "result"),
    [
        (r"a \verb|\input{x.tex}| b", r"a | b"),
        (r"a \verb*|\input{x.tex}| b", r"a | b"),
        (r"a \verb**x* b", r"a | b"),
        (r"\verb|%| \input{x.tex}", r"| \input{x.tex}"),
        (r"\verb%x% \input{x.tex} % comment", r"| \input{x.tex} "),
        (r"\verb|\input{x.tex}", r"\verb|\input{x.tex}"),
        (r"\verb |x| \input{y.tex}", r"\verb |x| \input{y.tex}"),
        (r"\verbatiminput{x}", r"\verbatiminput{x}"),
        (r"\\verb|x|", r"\\verb|x|"),
    ],
)
def test_lexer_verb(line: str, result: str):
    r"""`\verb` is skipped up to its closing delimiter on the same line."""
    assert _live_code([line]) == [result]


@pytest.mark.parametrize(
    ("lines", "result"),
    [
        (
            [
                r"a \begin{verbatim} \input{x.tex}",
                r"\input{y.tex} % z",
                r"50% \end{verbatim} \input{w.tex}",
            ],
            [r"a \begin{verbatim}", "", r"\end{verbatim} \input{w.tex}"],
        ),
        (
            [r"\begin {lstlisting}[language=TeX]", r"\end {lstlisting}", r"\end{lstlisting} b"],
            [r"\begin {lstlisting}", "", r"\end{lstlisting} b"],
        ),
        (
            [r"\begin{verbatim}\begin{verbatim}\end{verbatim} a\end{verbatim}"],
            [r"\begin{verbatim}|\end{verbatim} a\end{verbatim}"],
        ),
        ([r"\begin{alltt}\input{x.tex}\end{alltt}"], [r"\begin{alltt}\input{x.tex}\end{alltt}"]),
        (
            [r"\begin{comment}\input{x.tex}\end{comment}"],
            [r"\begin{comment}\input{x.tex}\end{comment}"],
        ),
        ([r"% \begin{verbatim}", r"\input{x.tex}"], ["", r"\input{x.tex}"]),
        ([r"\verb|\begin{verbatim}| \input{x.tex}"], [r"| \input{x.tex}"]),
        ([r"a \end{document} b", "c"], [r"a \end{document}", ""]),
        (
            [r"\begin{verbatim}", r"\end{document}", r"\end{verbatim}"],
            [r"\begin{verbatim}", "", r"\end{verbatim}"],
        ),
    ],
)
def test_lexer_environments(lines: list[str], result: list[str]):
    r"""Skipped environments end at the first exact `\end{name}`, and no code follows the end."""
    assert _live_code(lines) == result


def test_lexer_custom_environment():
    """Only the given environments are skipped."""
    lines = ["\\begin{hide}\\input{x.tex}", "\\end{hide}\\begin{verbatim}\\input{y.tex}"]
    assert _live_code(lines, frozenset({"hide"})) == [
        "\\begin{hide}",
        "\\end{hide}\\begin{verbatim}\\input{y.tex}",
    ]


def test_scan_latex_deps_escaped_percent(monkeypatch, path_tmp):
    """An escaped percent sign does not start a comment."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("50\\% of the cases \\input{esc.tex}\n")
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("esc.tex",)


def test_scan_latex_deps_no_final_newline(monkeypatch, path_tmp):
    """The last line of a source without a final newline is scanned completely."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Text\n\\includegraphics{gen.pdf}")
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("gen.pdf",)


def test_scan_latex_deps_include(monkeypatch, path_tmp):
    r"""Files included with `\include` are scanned recursively, like `\input`."""
    monkeypatch.chdir(path_tmp)
    with open("main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\includeonly{ch1}\n\\include{ch1.tex}\n\\include { ch2.tex }\n")
    with open("ch1.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\\includegraphics{fig.pdf}\n\\bibliography{refs.bib}\n")
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("ch1.tex", "ch2.tex", "fig.pdf")
    assert deps.bib == ("refs.bib",)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (r"\input{intro}", "intro"),
        (r"\input{data.v2}", "data.v2"),
        (r"\include{ch1}", "ch1"),
        (r"\include{ch.v2}", "ch.v2"),
        (r"\subimport{sub/}{part}", "sub/part"),
        (r"\includefrom{sub/}{part.v2}", "sub/part.v2"),
        (r"\subfile{sub/part}", "sub/part"),
        (r"\includegraphics{photo}", "photo"),
        (r"\includegraphics{fig.v2}", "fig.v2"),
        (r"\includepdf{doc}", "doc"),
        (r"\includepdf{doc.v2}", "doc.v2"),
    ],
)
def test_scan_latex_deps_as_written(monkeypatch, path_tmp, source: str, expected: str):
    """File names are taken as written, without adding an extension."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"{source}\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (expected,)


def test_scan_latex_deps_subfile_class_as_written(monkeypatch, path_tmp):
    """The main file in the class option of a subfile is taken as written."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {"sub.tex": "\\documentclass[main]{subfiles}\n\\begin{document}\n\\end{document}\n"}
    )
    deps = scan_latex_deps("sub.tex", "./", do_amend=False)
    assert deps.inp == ("main",)


def _write_files(files: dict[str, str]):
    for path, text in files.items():
        Path(path).parent.normpath().makedirs_p()
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


SUBFILE_PROJECT = {
    "main.tex": (
        "\\documentclass{article}\n"
        "\\input{pre.tex}\n"
        "\\usepackage{subfiles}\n"
        "%STEPUP inp main-preamble.txt\n"
        "\\begin{document}\n"
        "\\subfile{chap/ch1.tex}\n"
        "\\subfileinclude { chap/ch2.v2.tex }\n"
        "%STEPUP out main-body.txt\n"
        "\\includegraphics{main-fig.pdf}\n"
        "\\end{document}\n"
    ),
    "pre.tex": "\\usepackage{graphicx}\n",
    "chap/ch1.tex": (
        "% The preamble of a subfile is skipped in the main document.\n"
        "\\documentclass[../main.tex]{subfiles}\n"
        "\\input{ch1-preamble.tex}\n"
        "%STEPUP out ch1-preamble.txt\n"
        "\\begin{document}\n"
        "\\input{sec.tex}\n"
        "\\includegraphics{fig.pdf}\n"
        "\\subfile{sub/deep.tex}\n"
        "%STEPUP inp ch1-body.txt\n"
        "\\end{document}\n"
        "\\input{ch1-after.tex}\n"
    ),
    "chap/ch2.v2.tex": (
        "\\documentclass[../main.tex]{subfiles}\n\\begin{document}\nText\n\\end{document}\n"
    ),
    "chap/sec.tex": "\\includegraphics{sec-fig.pdf}\n",
    "chap/sub/deep.tex": "\\includegraphics{deep-fig.pdf}\n",
}


def test_scan_latex_deps_subfile(monkeypatch, path_tmp):
    """Subfiles are scanned relative to their own directory, without their preamble."""
    monkeypatch.chdir(path_tmp)
    _write_files(SUBFILE_PROJECT)
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (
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
    )
    assert deps.out == ("main-body.txt",)


def test_scan_latex_deps_subfile_standalone(monkeypatch, path_tmp):
    """A subfile compiled on its own depends on the preamble of the main file."""
    monkeypatch.chdir(path_tmp)
    _write_files(SUBFILE_PROJECT)
    deps = scan_latex_deps("chap/ch1.tex", do_amend=False)
    # The `\\input` after `\\end{document}` is not read.
    assert deps.inp == (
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
    )
    assert deps.out == ("chap/ch1-preamble.txt",)


def test_scan_latex_deps_subfile_without_documentclass(monkeypatch, path_tmp):
    r"""A subfile without `\documentclass` is scanned completely, as LaTeX reads it."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {"main.tex": "\\subfile{part.tex}\n", "part.tex": "\\input{a.tex}\n\\input{b.tex}\n"}
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("a.tex", "b.tex", "part.tex")


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (r"\import{sub/}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\import*{sub/}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subimport{sub}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subimport * { sub/ } { a.tex }", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\inputfrom{sub/}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subinputfrom{sub/}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\includefrom{sub/}{a.tex}", ["sub/a.tex", "sub/fig.pdf"]),
        (r"\subincludefrom{sub/}{a.v2.tex}", ["sub/a.v2.tex", "sub/fig2.pdf"]),
        (r"\subinputfrom{sub/}{a.v2}", ["sub/a.v2"]),
        (r"\import{sub/}{deeper/b.tex}", ["sub/deeper/b.tex", "sub/fig.pdf"]),
    ],
)
def test_scan_latex_deps_import_commands(monkeypatch, path_tmp, source: str, expected: list[str]):
    """The commands of the `import` package change the root directory of the included file."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": f"{source}\n",
            "sub/a.tex": "\\includegraphics{fig.pdf}\n",
            "sub/a.v2.tex": "\\includegraphics{fig2.pdf}\n",
            # Paths in a file imported from a subdirectory remain relative to the import directory.
            "sub/deeper/b.tex": "\\includegraphics{fig.pdf}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == tuple(expected)


def test_scan_latex_deps_nested_import(monkeypatch, path_tmp):
    """Commands of the `import` package in an imported file are relative to its root directory."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\import{a/}{outer.tex}\n",
            "a/outer.tex": (
                "\\import{b/}{x.tex}\n\\subimport{c/}{y.tex}\n\\input{z.tex}\n\\subfile{d/s.tex}\n"
                "\\includegraphics{outer-fig.pdf}\n"
            ),
            "a/b/x.tex": "\\includegraphics{x-fig.pdf}\n",
            "a/c/y.tex": "\\input{w.tex}\n\\subimport{e/}{v.tex}\n",
            "a/c/e/v.tex": "\\includegraphics{v-fig.pdf}\n",
            "a/d/s.tex": "\\includegraphics{s-fig.pdf}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (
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
    )


BIBLIOGRAPHY_ROOT_CASES = [
    # Without the `subfiles` package, BibTeX reads the files relative to the main file.
    ("\\import{chap/}{ch.tex}\n", "refs.bib"),
    ("\\subimport{chap/}{ch.tex}\n", "refs.bib"),
    ("\\input{chap/ch.tex}\n", "refs.bib"),
    ("%\\usepackage{subfiles}\n\\subimport{chap/}{ch.tex}\n", "refs.bib"),
    # The `subfiles` package makes them relative to the root directory of the source.
    ("\\usepackage{subfiles}\n\\subimport{chap/}{ch.tex}\n", "chap/refs.bib"),
    ("\\usepackage[x]{ import , subfiles }\n\\import{chap/}{ch.tex}\n", "chap/refs.bib"),
    ("\\input{pre.tex}\n\\subimport{chap/}{ch.tex}\n", "chap/refs.bib"),
    ("\\subfile{chap/ch.tex}\n", "chap/refs.bib"),
    ("\\usepackage{subfiles}\n\\input{chap/ch.tex}\n", "refs.bib"),
]


@pytest.mark.parametrize(("main", "expected"), BIBLIOGRAPHY_ROOT_CASES)
def test_scan_latex_deps_bibliography_root(monkeypatch, path_tmp, main: str, expected: str):
    r"""The files of `\bibliography` follow the import directory only with `subfiles`."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": main,
            "pre.tex": "\\RequirePackage{subfiles}\n",
            "chap/ch.tex": "\\bibliography{refs.bib}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.bib == (expected,)


def test_scan_latex_deps_bibliography_subfile_standalone(monkeypatch, path_tmp):
    r"""In a subfile compiled on its own, the files of `\bibliography` follow its own directory."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\documentclass{article}\n\\usepackage{subfiles}\n"
                "\\begin{document}\n\\subfile{chap/ch.tex}\n\\end{document}\n"
            ),
            "chap/ch.tex": (
                "\\documentclass[../main.tex]{subfiles}\n\\begin{document}\n"
                "\\bibliography{refs.bib}\n\\subimport{sec/}{s.tex}\n\\end{document}\n"
            ),
            "chap/sec/s.tex": "\\bibliography{other.bib}\n",
        }
    )
    deps = scan_latex_deps("chap/ch.tex", do_amend=False)
    assert deps.bib == ("chap/refs.bib", "chap/sec/other.bib")


def test_find_latex_roots(monkeypatch, path_tmp):
    """Each source, including a missing one, is given the root directory of the first inclusion."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\import{a/}{outer.tex}\n\\input{a/c/y.tex}\n",
            "a/outer.tex": "\\subimport{c/}{y.tex}\n\\input{z.tex}\n\\subimport{e/}{missing.tex}\n",
            "a/c/y.tex": "\\input{w.tex}\n",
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
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ()


def test_scan_latex_deps_quoted(monkeypatch, path_tmp):
    """Quotes in file names are removed, as LaTeX does."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                '\\input{"my chapters/ch.tex"}\n'
                '\\include{"ch two.tex"}\n'
                '\\subimport{"sub dir/"}{"a b.tex"}\n'
                '\\includegraphics{"my photo".png}\n'
                '\\bibliography{"my refs.bib"}\n'
            ),
            "my chapters/ch.tex": '\\includegraphics{"fig one.png"}\n',
            "sub dir/a b.tex": "\\input{inner.tex}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (
        "ch two.tex",
        "fig one.png",
        "my chapters/ch.tex",
        "my photo.png",
        "sub dir/a b.tex",
        "sub dir/inner.tex",
    )
    assert deps.bib == ("my refs.bib",)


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
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ()
    assert deps.bib == ()


def test_scan_latex_deps_subfix(monkeypatch, path_tmp):
    r"""The path in `\subfix` is relative to the directory of the subfile."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\begin{document}\n\\subfile{chap/ch1.tex}\n\\end{document}\n",
            "chap/ch1.tex": (
                "\\documentclass[../main.tex]{subfiles}\n"
                "\\begin{document}\n"
                "\\includegraphics{\\subfix{fig.pdf}}\n"
                "\\includegraphics[width=1cm]{\\subfix {fig.png}}\n"
                "\\verbatiminput{\\subfix{code.py}}\n"
                "\\end{document}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("chap/ch1.tex", "chap/code.py", "chap/fig.pdf", "chap/fig.png")


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (r"\includegraphics*[width=3cm]{fig.pdf}", "fig.pdf"),
        (r"\includegraphics[0,0][10,10]{fig.png}", "fig.png"),
        (r"\includegraphics<2->[width=3cm]{fig.png}", "fig.png"),
        (r"\includegraphics<2>{fig.png}", "fig.png"),
        (r"\lstinputlisting[language=Python]{code.py}", "code.py"),
        (r"\lstinputlisting{Makefile}", "Makefile"),
        (r"\inputminted{python}{code.py}", "code.py"),
        (r"\inputminted[linenos]{python}{code.py}", "code.py"),
        (r"\VerbatimInput{out.txt}", "out.txt"),
        (r"\BVerbatimInput[fontsize=\small]{out.txt}", "out.txt"),
        (r"\LVerbatimInput{out.txt}", "out.txt"),
        (r"\VerbatimInput*{out.txt}", "out.txt"),
        (r"\BVerbatimInput*[fontsize=\small]{out.txt}", "out.txt"),
        (r"\verbatiminput{data}", "data"),
        (r"\verbatiminput{code.txt}", "code.txt"),
        (r"\verbatiminput*{code.txt}", "code.txt"),
    ],
)
def test_scan_latex_deps_file_commands(monkeypatch, path_tmp, line: str, expected: str):
    """The optional arguments of the commands that read a file are skipped."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"{line}\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (expected,)


def test_scan_latex_deps_braces_in_argument(monkeypatch, path_tmp):
    """Braces that protect a dot in a file name are removed after the extension is known."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\includegraphics{{fig.v2}.png}\n\\includepdf{{doc.v1}.pdf}\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("doc.v1.pdf", "fig.v2.png")


@pytest.mark.parametrize(
    "name",
    [
        "verbatim",
        "verbatim*",
        "filecontents",
        "filecontents*",
        "lstlisting",
        "Verbatim",
        "Verbatim*",
        "BVerbatim",
        "LVerbatim",
        "SaveVerbatim",
        "VerbatimOut",
        "minted",
    ],
)
def test_scan_latex_deps_verbatim_environment(monkeypatch, path_tmp, name: str):
    """References in a verbatim environment are not scanned, but those after it are."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                f"\\begin{{{name}}}{{arg}}\n\\input{{inside.tex}}\n\\bibliography{{inside.bib}}\n"
                f"50% \\end {{{name}}} \\end{{{name}}} \\includegraphics{{after.pdf}}\n"
                "\\input{after.tex}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("after.pdf", "after.tex")
    assert deps.bib == ()


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (r"\verb|\input{x.tex}| \input{a.tex}", ["a.tex"]),
        (r"\verb*|\input{x.tex}| \input{a.tex}", ["a.tex"]),
        (r"\verb|%| \input{a.tex}", ["a.tex"]),
        (r"\verb!\includegraphics{x.pdf}! and \verb+\bibliography{x.bib}+", []),
        (r"\verb|\input{a.tex}", ["a.tex"]),
    ],
)
def test_scan_latex_deps_verb(monkeypatch, path_tmp, line: str, expected: list[str]):
    r"""References in `\verb` are not scanned."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"{line}\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == tuple(expected)
    assert deps.bib == ()


@pytest.mark.parametrize(
    ("preamble", "skipped"),
    [
        ("", []),
        ("\\usepackage{comment}\n", ["comment"]),
        ("\\usepackage{verbatim}\n", ["comment"]),
        ("\\usepackage{graphicx,verbatim}\n", ["comment"]),
        ("%\\usepackage{comment}\n", []),
        ("\\usepackage{comment}\n\\includecomment{comment}\n", []),
        ("\\usepackage{comment}\n\\specialcomment{comment}{}{}\n", []),
        ("\\usepackage{comment}\n\\excludecomment{hide}\n", ["comment", "hide"]),
        ("\\usepackage{verbatim}\n\\excludecomment{hide}\n", ["comment"]),
        ("\\excludecomment{hide}\n", []),
        ("\\input{pre.tex}\n", ["comment"]),
        ("\\newenvironment{comment}{\\color{red}}{}\n", []),
    ],
)
def test_scan_latex_deps_comment(monkeypatch, path_tmp, preamble: str, skipped: list[str]):
    """The `comment` environment is skipped only when `comment` or `verbatim` defines it."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                f"\\documentclass{{article}}\n{preamble}\\begin{{document}}\n"
                "\\begin{comment}\n\\input{comment.tex}\n\\end{comment}\n"
                "\\begin{hide}\n\\input{hide.tex}\n\\end{hide}\n"
                "\\input{after.tex}\n\\end{document}\n"
            ),
            "pre.tex": "\\usepackage{comment}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    expected = {"after.tex", "comment.tex", "hide.tex"} - {f"{name}.tex" for name in skipped}
    if "pre" in preamble:
        expected.add("pre.tex")
    assert deps.inp == tuple(sorted(expected))


def test_scan_latex_deps_comment_subfile_standalone(monkeypatch, path_tmp):
    """In a subfile compiled on its own, the preamble of the main file defines `comment`."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\documentclass{article}\n\\usepackage{subfiles,comment}\n"
                "\\excludecomment{hide}\n\\begin{document}\n\\subfile{chap/ch.tex}\n\\end{document}\n"
            ),
            "chap/ch.tex": (
                "\\documentclass[../main.tex]{subfiles}\n\\begin{document}\n"
                "\\begin{comment}\n\\input{old.tex}\n\\end{comment}\n"
                "\\begin{hide}\n\\includegraphics{hidden.pdf}\n\\end{hide}\n"
                "\\input{new.tex}\n\\end{document}\n"
            ),
        }
    )
    deps = scan_latex_deps("chap/ch.tex", do_amend=False)
    assert deps.inp == ("chap/new.tex", "main.tex")
    deps = scan_latex_deps("main.tex", do_amend=False)
    assert deps.inp == ("chap/ch.tex", "chap/new.tex")


def test_scan_latex_deps_markers_in_skipped_code(monkeypatch, path_tmp):
    r"""Markers inside a skipped block or after `\end{document}` are ignored."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\usepackage{comment}\n"
                "\\begin{comment} %STEPUP ignore\n"
                "\\input{live.tex}\n"
                "\\begin{verbatim}\n"
                "%STEPUP inp in-block.txt\n%STEPUP out in-block.txt\n%STEPUP vol in-block.txt\n"
                "\\input{ignored.tex} %STEPUP ignore\n"
                "\\end{verbatim}\n"
                "%STEPUP inp before-end.txt\n"
                "\\end{document}\n"
                "%STEPUP inp after.txt\n%STEPUP out after.txt\n%STEPUP vol after.txt\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("before-end.txt", "live.tex")
    assert deps.out == ()
    assert deps.vol == ()


@pytest.mark.parametrize(
    ("line", "kind", "path"),
    [
        ("  %STEPUP inp indented.pdf", "inp", "indented.pdf"),
        ("\t%STEPUP out indented.pdf", "out", "indented.pdf"),
        ("%STEPUP  vol \t two spaces.pdf  ", "vol", "two spaces.pdf"),
        ("%STEPUP inp my figures/a b.pdf", "inp", "my figures/a b.pdf"),
        ("%STEPUP  ignore \\input{hidden.tex}", None, None),
        ("% STEPUP builds this figure", None, None),
    ],
)
def test_scan_latex_deps_valid_marker(monkeypatch, path_tmp, line, kind, path):
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": f"\\input{{a.tex}}\n{line}\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    declared = {"inp": (), "out": (), "vol": ()}
    if kind is not None:
        declared[kind] = (path,)
    assert deps.inp == tuple(sorted(("a.tex", *declared["inp"])))
    assert deps.out == declared["out"]
    assert deps.vol == declared["vol"]


INVALID_MARKERS = [
    ("%STEPUP input x.pdf", "followed by `inp`, `out`, `vol` or `ignore`, found 'input'"),
    ("%STEPUP inp", "The marker has no path"),
    ("%STEPUP out   ", "The marker has no path"),
    ("%STEPUPinp x.pdf", "found no word"),
    ("%REPREP inp x.pdf", "Replace `%REPREP` by `%STEPUP`"),
    ("  %REPREP ignore", "Replace `%REPREP` by `%STEPUP`"),
    ("%STEPUP inp x.pdf % comment", "The path contains a `%`"),
]


@pytest.mark.parametrize(("line", "reason"), INVALID_MARKERS)
def test_scan_latex_deps_invalid_marker(monkeypatch, path_tmp, line, reason):
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\input{sub.tex}\n", "sub.tex": f"First line.\n{line}\n"})
    message = rf"Invalid marker on line 2 of 'sub\.tex': {re.escape(repr(line.strip()))}\. .*"
    with pytest.raises(ReportedError, match=message) as excinfo:
        scan_latex_deps("main.tex", "./", do_amend=False)
    assert reason in str(excinfo.value)


def test_scan_latex_deps_invalid_markers_reported_once(monkeypatch, path_tmp):
    """All invalid markers are reported, each once, also when a source is scanned twice."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            # The comment package makes the scan run twice.
            "main.tex": "\\usepackage{comment}\n\\input{sub.tex}\n\\input{sub.tex}\n",
            "sub.tex": "%STEPUP inp\n%STEPUP inp ok.pdf\n%REPREP vol x.pdf\n",
        }
    )
    with pytest.raises(ReportedError) as excinfo:
        scan_latex_deps("main.tex", "./", do_amend=False)
    lines = str(excinfo.value).splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("Invalid marker on line 1 of 'sub.tex'")
    assert lines[1].startswith("Invalid marker on line 3 of 'sub.tex'")


@pytest.mark.parametrize(("line", "reason"), INVALID_MARKERS)
def test_scan_latex_deps_invalid_marker_skipped(monkeypatch, path_tmp, line, reason):
    """Lines in skipped code are not checked."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\usepackage{comment}\n"
                f"\\begin{{verbatim}}\n{line}\n\\end{{verbatim}}\n"
                f"\\begin{{comment}}\n{line}\n\\end{{comment}}\n"
                f"\\end{{document}}\n{line}\n"
            )
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ()


def test_scan_latex_deps_after_end_document(monkeypatch, path_tmp):
    r"""LaTeX stops reading at `\end{document}`, also in an included file."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\documentclass{article}\n\\begin{document}\n\\input{a.tex}\n"
                "\\input{body.tex}\n\\includegraphics{b.pdf}\n\\bibliography{refs.bib}\n"
                "\\end{document}\n\\includegraphics{oldfig.pdf}\n"
            ),
            "body.tex": (
                "\\includegraphics{c.pdf} \\end{document} \\includegraphics{d.pdf}\n"
                "\\input{e.tex}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("a.tex", "body.tex", "c.pdf")
    assert deps.bib == ()


def test_scan_latex_deps_end_document_subfile(monkeypatch, path_tmp):
    r"""In a subfile, `\end{document}` may only end the file that contains it.

    The results of `pdflatex` with the `subfiles` package in TeX Live 2026 are given per file.
    """
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\begin{document}\n\\subfile{sub.tex}\n\\input{after-sub.tex}\n"
                "\\subfile{ends.tex}\n\\input{after-ends.tex}\n"
                "\\subfile{noclass.tex}\n\\input{after-noclass.tex}\n\\end{document}\n"
            ),
            # Reads the rest of the line with `\end{document}`, and then the main file.
            "sub.tex": (
                "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\input{in-sub.tex}\n"
                "\\end{document} \\input{rest-sub.tex}\n\\input{after-sub-end.tex}\n"
            ),
            # Reads after-end, but the `\end{document}` of ends.tex then ends the document,
            # so after-ends is scanned, but not read by LaTeX.
            "ends.tex": (
                "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\input{end.tex}\n"
                "\\input{after-end.tex}\n\\end{document}\n"
            ),
            "end.tex": "\\end{document} \\input{rest-end.tex}\n\\input{after-rest-end.tex}\n",
            # A subfile without `\documentclass` ends the document.
            "noclass.tex": "\\end{document}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == (
        "after-end.tex",
        "after-ends.tex",
        "after-sub.tex",
        "end.tex",
        "ends.tex",
        "in-sub.tex",
        "noclass.tex",
        "rest-end.tex",
        "rest-sub.tex",
        "sub.tex",
    )
    # Compiled on its own, the subfile ends at the first `\end{document}`.
    deps = scan_latex_deps("ends.tex", "./", do_amend=False)
    assert deps.inp == ("end.tex", "main.tex")


def test_scan_latex_deps_endinput(monkeypatch, path_tmp):
    r"""LaTeX stops reading a file after the line with `\endinput`."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "Before\n\\input{sub.tex}\nAfter.\n",
            "sub.tex": (
                "Sub text.\n\\endinput\nOld: \\input{old.tex} \\includegraphics{oldfig.pdf}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("sub.tex",)


def test_scan_latex_deps_endinput_rest_of_line(monkeypatch, path_tmp):
    r"""LaTeX still reads the rest of the line with `\endinput`, also in the main file."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\input{sub.tex}\n\\endinput \\includegraphics{a.pdf}\n\\includegraphics{b.pdf}\n"
            ),
            "sub.tex": (
                "\\includegraphics{c.pdf}\\endinput\\includegraphics{d.pdf}\n"
                "\\includegraphics{e.pdf}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("a.pdf", "c.pdf", "d.pdf", "sub.tex")


def test_scan_latex_deps_endinput_subfile_preamble(monkeypatch, path_tmp):
    r"""An `\endinput` in the preamble of a subfile does not hide its body in the main document.

    The `subfiles` package skips the preamble, so LaTeX does not execute that `\endinput`.
    """
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": (
                "\\documentclass{article}\n\\usepackage{subfiles}\n"
                "\\begin{document}\n\\subfile{sub/s.tex}\n\\end{document}\n"
            ),
            "sub/s.tex": (
                "\\documentclass[../main.tex]{subfiles}\n"
                "\\providecommand\\x{}\\ifx\\x\\undefined\\endinput\\fi\n"
                "\\begin{document}\nHello \\includegraphics{fig.pdf}\nWorld\n\\end{document}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("sub/fig.pdf", "sub/s.tex")


def test_scan_latex_deps_endinput_subfile_body(monkeypatch, path_tmp):
    r"""An `\endinput` in the body of a subfile stops the scan of the subfile."""
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\usepackage{subfiles}\n\\subfile{sub.tex}\n\\input{after.tex}\n",
            "sub.tex": (
                "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n"
                "\\includegraphics{a.pdf}\n\\endinput\n\\includegraphics{old.pdf}\n\\end{document}\n"
            ),
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("a.pdf", "after.tex", "sub.tex")


@pytest.mark.parametrize(
    ("sub", "result"),
    [
        # The example document after `\endinput` is not read, so it does not end the document.
        (
            "\\endinput\n\\begin{document}\n\\includegraphics{old.pdf}\n\\end{document}\n",
            ["after.tex", "sub.tex"],
        ),
        # LaTeX reads the rest of the line with `\endinput`, which ends the document.
        ("\\endinput\\end{document}\n", ["sub.tex"]),
    ],
)
def test_scan_latex_deps_endinput_end_document(monkeypatch, path_tmp, sub: str, result: list):
    r"""Only an `\end{document}` up to the line with `\endinput` ends the document."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\input{sub.tex}\n\\input{after.tex}\n", "sub.tex": sub})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == tuple(result)


def test_lexer_endinput_per_line():
    r"""`LatexLexer.end_input` only refers to the last line passed to `live_spans()`."""
    lexer = LatexLexer()
    lexer.live_spans("a \\endinput b")
    assert lexer.end_input == 2
    lexer.live_spans("c")
    assert lexer.end_input is None


@pytest.mark.parametrize(
    "sub",
    [
        "% \\endinput\n\\input{kept.tex}\n",
        "\\verb|\\endinput| \\input{kept.tex}\n",
        "\\\\endinput\n\\input{kept.tex}\n",
        "\\endinputx\n\\input{kept.tex}\n",
        "\\begin{verbatim}\n\\endinput\n\\end{verbatim}\n\\input{kept.tex}\n",
    ],
)
def test_scan_latex_deps_endinput_skipped(monkeypatch, path_tmp, sub: str):
    r"""An `\endinput` that LaTeX does not execute does not stop the scan."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\input{sub.tex}\n", "sub.tex": sub})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("kept.tex", "sub.tex")


def test_scan_latex_deps_iffalse(monkeypatch, path_tmp):
    r"""Conditionals are not evaluated, so the code in `\iffalse` is still scanned."""
    monkeypatch.chdir(path_tmp)
    _write_files({"main.tex": "\\iffalse\n\\input{old.tex}\n\\fi\n"})
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("old.tex",)


def test_scan_latex_deps_cycle(monkeypatch, path_tmp):
    """Sources that include each other are scanned once.

    With `pdflatex`, the document prints "AB", because `a.tex` is only read once.
    """
    monkeypatch.chdir(path_tmp)
    _write_files(
        {
            "main.tex": "\\input{a.tex}\n",
            "a.tex": "\\ifdefined\\aloaded\\else\\def\\aloaded{}A\\input{b.tex}\\fi\n",
            "b.tex": "B\\input{a.tex}\\includegraphics{fig.pdf}\n",
        }
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("a.tex", "b.tex", "fig.pdf")


def test_scan_latex_deps_not_utf8(monkeypatch, path_tmp):
    monkeypatch.chdir(path_tmp)
    Path("main.tex").write_text("\\input{sub.tex}\n", encoding="utf-8")
    Path("sub.tex").write_bytes(b"First line.\nCaf\xe9\n")
    message = r"'sub\.tex' is not valid UTF-8: .* on line 2, column 4"
    with pytest.raises(ReportedError, match=message):
        scan_latex_deps("main.tex", "./", do_amend=False)


def test_scan_latex_deps_bom(monkeypatch, path_tmp):
    r"""A byte order mark is ignored, also before the `\documentclass` of a subfile."""
    monkeypatch.chdir(path_tmp)
    Path("main.tex").write_bytes(
        b"\xef\xbb\xbf\\documentclass{article}\n\\usepackage{subfiles}\n\\begin{document}\n"
        b"\\input{inc.tex}\n\\subfile{sub.tex}\n\\end{document}\n"
    )
    Path("inc.tex").write_bytes(b"\xef\xbb\xbf\\includegraphics{inc-fig.pdf}\n")
    Path("sub.tex").write_bytes(
        b"\xef\xbb\xbf\\documentclass[main.tex]{subfiles}\n\\input{sub-preamble.tex}\n"
        b"\\begin{document}\n\\includegraphics{sub-fig.pdf}\n\\end{document}\n"
    )
    deps = scan_latex_deps("main.tex", "./", do_amend=False)
    assert deps.inp == ("inc-fig.pdf", "inc.tex", "sub-fig.pdf", "sub.tex")
