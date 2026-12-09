# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.latex_deps."""

import pytest

from stepup.core.path import Path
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
