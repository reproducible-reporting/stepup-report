# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.latex_deps."""

import pytest

from stepup.report.latex_deps import scan_latex_deps, strip_latex_comment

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
