# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.flatten_latex."""

import sys

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.flatten_latex import flatten_latex, main, rewrite_line

MAIN_TEX = r"""
\begin{document}
\input{table.tex}
\includegraphics{smile.pdf}\cite{knuth:1984}
\import{sub}{foo.tex}
\end{document}
"""

TABLE_TEX = "This is a table.\n"

FOO_TEX = r"""This is a foo.
\includegraphics[width=5cm]{smile.pdf}
\bibliography{references.bib}
\input{other.tex}
"""

OTHER_TEX = "Another line.\n"

EXPECTED = r"""
\begin{document}
This is a table.
\includegraphics{../smile.pdf}\cite{knuth:1984}
This is a foo.
\includegraphics[width=5cm]{../sub/smile.pdf}
\bibliography{../references.bib}
Another line.
\end{document}
"""

CREATE_FILES = {
    "main.tex": MAIN_TEX,
    "table.tex": TABLE_TEX,
    "sub/foo.tex": FOO_TEX,
    "sub/other.tex": OTHER_TEX,
}


def test_latex_flat(path_tmp):
    for filename, contents in CREATE_FILES.items():
        path_dst = path_tmp / filename
        path_dst.parent.makedirs_p()
        with open(path_dst, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(contents)
    flatdir = path_tmp / "flat"
    flatdir.makedirs_p()
    with open(flatdir / "main.tex", "w", encoding="utf-8", newline="\n") as fh:
        flatten_latex(path_tmp / "main.tex", fh, flatdir)
    with open(flatdir / "main.tex", encoding="utf-8") as fh:
        result = fh.read()
    assert result.strip() == EXPECTED.strip()


def test_latex_flat_simple(path_tmp):
    with open(path_tmp / "main.tex", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Not so much to see here.")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    with open(path_tmp / "flat.tex", encoding="utf-8") as fh:
        result = fh.read()
    assert result.strip() == "Not so much to see here."


def test_latex_flat_empty(path_tmp):
    with open(path_tmp / "main.tex", "w", encoding="utf-8", newline="\n") as fh:
        pass
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    with open(path_tmp / "flat.tex", encoding="utf-8") as fh:
        result = fh.read()
    assert result.strip() == ""


def test_latex_flat_no_final_newline(path_tmp):
    r"""An `\input` on the last line without a final newline is flattened."""
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    (path_tmp / "main.tex").write_text("First line.\n\\input{table.tex}", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert inp_paths == [path_tmp / "table.tex"]
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == "First line.\n" + TABLE_TEX


@pytest.mark.parametrize("sub", ["Hello % end of sub", "Hello"])
def test_latex_flat_included_no_final_newline(path_tmp: Path, sub: str):
    """The line after an included file without a final newline stays on its own line."""
    (path_tmp / "sub.tex").write_text(sub, encoding="utf-8")
    (path_tmp / "main.tex").write_text("\\input{sub.tex}\n\\section{Important}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == f"{sub}\n\\section{{Important}}\n"


def test_latex_flat_escaped_percent(path_tmp):
    r"""An escaped percent sign does not hide an `\input` after it."""
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    (path_tmp / "main.tex").write_text("50\\% of \\input{table.tex}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert (
        error == rf"Could not parse '50\%of\input{{table.tex}}' on line 1 of '{path_tmp}/main.tex'."
    )


INCLUDE_MAIN_TEX = r"""\begin{document}
\include{ch1.tex}
\include {sub/ch2.tex}
\end{document}
"""

INCLUDE_EXPECTED = r"""\begin{document}
\clearpage
Chapter one.
\clearpage
\clearpage
Chapter two.
\includegraphics{../smile.pdf}
This is a table.
\clearpage
\end{document}
"""


def test_latex_flat_include(path_tmp: Path):
    r"""An `\include` is replaced by the file between two `\clearpage` commands."""
    (path_tmp / "sub").makedirs_p()
    (path_tmp / "flat").makedirs_p()
    (path_tmp / "main.tex").write_text(INCLUDE_MAIN_TEX, encoding="utf-8")
    (path_tmp / "ch1.tex").write_text("Chapter one.\n", encoding="utf-8")
    # Paths in a file included with `\include` are relative to the main file, not to `sub`.
    (path_tmp / "sub/ch2.tex").write_text(
        "Chapter two.\n\\includegraphics{smile.pdf}\n\\input{table.tex}\n", encoding="utf-8"
    )
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [path_tmp / "ch1.tex", path_tmp / "sub/ch2.tex", path_tmp / "table.tex"]
    assert (path_tmp / "flat/main.tex").read_text(encoding="utf-8") == INCLUDE_EXPECTED


@pytest.mark.parametrize("nested", [r"\include{ch2.tex}", r"\input{part.tex}"])
def test_latex_flat_include_nested(path_tmp: Path, nested: str):
    r"""An `\include` in a file included with `\include` is an error, as in LaTeX."""
    (path_tmp / "main.tex").write_text("\\include{ch1.tex}\n", encoding="utf-8")
    (path_tmp / "ch1.tex").write_text(f"Chapter one.\n{nested}\n", encoding="utf-8")
    (path_tmp / "part.tex").write_text("\\include{ch2.tex}\n", encoding="utf-8")
    (path_tmp / "ch2.tex").write_text("Chapter two.\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    path_nested = path_tmp / ("ch1.tex" if nested.startswith(r"\include") else "part.tex")
    line = 2 if nested.startswith(r"\include") else 1
    assert error == (
        rf"Could not flatten '\include{{ch2.tex}}' on line {line} of '{path_nested}', "
        r"because \include cannot be nested."
    )


@pytest.mark.parametrize(
    ("sub", "expected"),
    [
        ("Sub text.\n\\endinput\nIgnored.\n", "Sub text.\n"),
        ("Sub text.\n  \\endinput  \nIgnored.\n", "Sub text.\n"),
        ("Sub text. \\endinput\nIgnored.\n", "Sub text. %\n"),
        ("Sub \\endinput text.\nIgnored.\n", "Sub text.\n"),
        ("Sub\\endinput text.\nIgnored.\n", "Subtext.\n"),
        ("Sub text.\n\\endinput % \\endinput\nIgnored.\n", "Sub text.\n% \\endinput\n"),
        ("Sub text.\n% \\endinput\nKept.\n", "Sub text.\n% \\endinput\nKept.\n"),
        ("Sub text.\n\\endinputx\nKept.\n", "Sub text.\n\\endinputx\nKept.\n"),
        ("Sub text.\n\\\\endinput\nKept.\n", "Sub text.\n\\\\endinput\nKept.\n"),
        ("\\verb|\\endinput| \\endinput\nIgnored.\n", "\\verb|\\endinput| %\n"),
    ],
)
def test_latex_flat_endinput(path_tmp: Path, sub: str, expected: str):
    r"""An included file ends at the line with `\endinput`, of which LaTeX still reads the rest."""
    (path_tmp / "main.tex").write_text("Before.\n\\input{sub.tex}\nAfter.\n", encoding="utf-8")
    (path_tmp / "sub.tex").write_text(sub, encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    result = (path_tmp / "flat.tex").read_text(encoding="utf-8")
    assert result == f"Before.\n{expected}After.\n"


def test_latex_flat_endinput_main(path_tmp: Path):
    r"""An `\endinput` in the main file is copied, because it has the same effect there."""
    main = "Text.\n\\endinput\nIgnored.\n"
    (path_tmp / "main.tex").write_text(main, encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == main


def test_latex_flat_endinput_main_stale(path_tmp: Path):
    r"""The lines after `\endinput` in the main file are copied unchanged, as LaTeX ignores them."""
    main = "\\input{sub.tex}\n\\endinput\n\\input{old.tex}\n"
    (path_tmp / "main.tex").write_text(main, encoding="utf-8")
    (path_tmp / "sub.tex").write_text("Sub text.\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert inp_paths == [path_tmp / "sub.tex"]
    result = (path_tmp / "flat.tex").read_text(encoding="utf-8")
    assert result == "Sub text.\n\\endinput\n\\input{old.tex}\n"


def test_latex_flat_endinput_subfile(path_tmp: Path):
    r"""A subfile with `\endinput` in its body needs no `\end{document}`."""
    (path_tmp / "main.tex").write_text(
        "\\usepackage{subfiles}\n\\subfile{sub.tex}\nAfter.\n", encoding="utf-8"
    )
    (path_tmp / "sub.tex").write_text(
        "\\documentclass[main.tex]{subfiles}\n\\begin{document}\nSub text.\n\\endinput\n",
        encoding="utf-8",
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == (
        "\\usepackage{subfiles}\n\\begingroup\nSub text.\n\\endgroup\nAfter.\n"
    )


def test_latex_flat_endinput_subfile_preamble(path_tmp: Path):
    r"""An `\endinput` in the preamble of a subfile is ignored, because LaTeX skips the preamble."""
    (path_tmp / "main.tex").write_text(
        "\\documentclass{article}\n\\usepackage{subfiles}\n"
        "\\begin{document}\n\\subfile{sub/s.tex}\n\\end{document}\n",
        encoding="utf-8",
    )
    (path_tmp / "sub").mkdir()
    (path_tmp / "sub/s.tex").write_text(
        "\\documentclass[../main.tex]{subfiles}\n"
        "\\providecommand\\x{}\\ifx\\x\\undefined\\endinput\\fi\n"
        "\\begin{document}\nHello \\includegraphics{fig.pdf}\nWorld\n\\end{document}\n",
        encoding="utf-8",
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == (
        "\\documentclass{article}\n\\usepackage{subfiles}\n\\begin{document}\n"
        "\\begingroup\nHello \\includegraphics{sub/fig.pdf}\nWorld\n\\endgroup\n\\end{document}\n"
    )


def test_latex_flat_includeonly(path_tmp: Path):
    r"""An `\includeonly` is an error, because the flattened file contains every chapter."""
    (path_tmp / "main.tex").write_text(
        "\\includeonly{ch1}\n\\begin{document}\n\\include{ch1.tex}\n", encoding="utf-8"
    )
    (path_tmp / "ch1.tex").write_text("Chapter one.\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == (
        rf"Could not flatten '\includeonly{{ch1}}' on line 1 of '{path_tmp}/main.tex', "
        r"because a flattened file contains every file included with \include."
    )


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (r"\bibliography{refs.bib}", r"\bibliography{../refs.bib}"),
        (r"\bibliography{refs.v2}", r"\bibliography{../refs.v2}"),
        (r"\bibliography {a.bib, b.bib}", r"\bibliography {../a.bib,../b.bib}"),
        (r"\bibliography{a.bib,/abs/b.bib}", r"\bibliography{../a.bib,/abs/b.bib}"),
        (r"\bibliographystyle{plain}", r"\bibliographystyle{plain}"),
        (r"\thebibliography{refs}", r"\thebibliography{refs}"),
    ],
)
def test_rewrite_line_bibliography(line: str, expected: str):
    r"""Each file of `\bibliography` is rewritten, but `\bibliographystyle` is not."""
    assert rewrite_line(line, Path("."), "flat") == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (r"\includegraphics*[width=3cm]{fig.pdf}", r"\includegraphics*[width=3cm]{../fig.pdf}"),
        (r"\includegraphics[0,0][10,10]{fig.png}", r"\includegraphics[0,0][10,10]{../fig.png}"),
        (
            r"\includegraphics<2->[width=3cm]{fig.pdf}",
            r"\includegraphics<2->[width=3cm]{../fig.pdf}",
        ),
        (r"\includepdf[pages=-]{doc.pdf}", r"\includepdf[pages=-]{../doc.pdf}"),
        (r"\lstinputlisting[language=C]{a.c}", r"\lstinputlisting[language=C]{../a.c}"),
        (r"\inputminted[linenos]{python}{a.py}", r"\inputminted[linenos]{python}{../a.py}"),
        (r"\VerbatimInput{a.txt}", r"\VerbatimInput{../a.txt}"),
        (r"\BVerbatimInput{a.txt}", r"\BVerbatimInput{../a.txt}"),
        (r"\LVerbatimInput{a.txt}", r"\LVerbatimInput{../a.txt}"),
        (r"\VerbatimInput*{a.txt}", r"\VerbatimInput*{../a.txt}"),
        (r"\verbatiminput{a.txt}", r"\verbatiminput{../a.txt}"),
        (r"\verbatiminput*{a.txt}", r"\verbatiminput*{../a.txt}"),
        (r"\includegraphicsx{fig}", r"\includegraphicsx{fig}"),
    ],
)
def test_rewrite_line_file_commands(line: str, expected: str):
    """The path of each command that reads a file is rewritten, after its optional arguments."""
    assert rewrite_line(line, Path("."), "flat") == expected


ABSOLUTE_PATHS = ["/data/smile.pdf"]
if sys.platform == "win32":
    ABSOLUTE_PATHS.append("D:/data/smile.pdf")


@pytest.mark.parametrize("path", ABSOLUTE_PATHS)
def test_rewrite_line_absolute(path):
    line = rf"\includegraphics[width=5cm]{{{path}}}"
    assert rewrite_line(line, Path("sub"), "flat") == line


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (r"\input{missing.tex}", "Could not locate the input file '{root}/missing.tex' on line 2"),
        (r"\input{table.tex} extra", r"Could not parse '\input{{table.tex}}extra' on line 2"),
        (r"\import{sub}", r"Could not parse '\import{{sub}}' on line 2"),
        (
            r"\include{missing.tex}",
            "Could not locate the input file '{root}/missing.tex' on line 2",
        ),
        (r"\include{table.tex} extra", r"Could not parse '\include{{table.tex}}extra' on line 2"),
    ],
)
def test_latex_flat_error(path_tmp: Path, line: str, message: str):
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    (path_tmp / "main.tex").write_text(f"First line.\n{line}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == f"{message.format(root=path_tmp)} of '{path_tmp}/main.tex'."


def test_latex_flat_quoted(path_tmp: Path):
    """Quotes in the name of an included file are removed, as LaTeX does, and spaces are kept."""
    (path_tmp / "my chapters").makedirs_p()
    (path_tmp / "my chapters" / "ch.tex").write_text("Chapter.\n", encoding="utf-8")
    (path_tmp / "ch two.tex").write_text("Second.\n", encoding="utf-8")
    (path_tmp / "sub dir").makedirs_p()
    (path_tmp / "sub dir" / "a b.tex").write_text("\\includegraphics{x y.pdf}\n", encoding="utf-8")
    (path_tmp / "main.tex").write_text(
        '\\input {"my chapters/ch.tex"} % comment\n'
        '\t\\include{ "ch two.tex" }\n'
        "\\subimport {sub dir/} {a b.tex}\n",
        encoding="utf-8",
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat" / "main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [
        path_tmp / "my chapters/ch.tex",
        path_tmp / "ch two.tex",
        path_tmp / "sub dir/a b.tex",
    ]
    expected = (
        "Chapter.\n\\clearpage\nSecond.\n\\clearpage\n\\includegraphics{../sub dir/x y.pdf}\n"
    )
    assert (path_tmp / "flat" / "main.tex").read_text(encoding="utf-8") == expected


@pytest.mark.parametrize(
    "line",
    [
        r"\input{\chapdir/table}",
        r"\subimport{\chapdir/}{table}",
        r"\input{#1}",
        r"\subimport{#1/}{table}",
    ],
)
def test_latex_flat_macro(path_tmp: Path, line: str):
    """An included file whose name contains a macro or a macro parameter cannot be flattened."""
    (path_tmp / "main.tex").write_text(f"{line}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == (
        f"Could not flatten '{line}' on line 1 of '{path_tmp}/main.tex', "
        "because the file name contains a macro or a macro parameter."
    )
    assert inp_paths == []


def test_main_error(path_tmp: Path, capsys: pytest.CaptureFixture):
    (path_tmp / "main.tex").write_text("First line.\n\\input{table.tex} extra\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-flatten-latex", "Could not parse .* on line 2 of"):
        main([path_tmp / "main.tex", path_tmp / "flat.tex"])
    assert not (path_tmp / "flat.tex").exists()


SUBFILE_MAIN_TEX = r"""\documentclass{article}
\usepackage{graphicx}
\usepackage{subfiles}
\begin{document}
\subfile{chap/ch1.tex}
\subfileinclude { chap/ch2.v2.tex }
\end{document}
"""

SUBFILE_CH1_TEX = r"""% Comments before the class are allowed.

\documentclass[../main.tex]{subfiles}
\input{ignored-preamble.tex}
\begin{document}
Chapter one.
\input{sec.tex}
\includegraphics{fig.pdf}
\lstinputlisting{\subfix{code.py}}
\includegraphics{\subfix{fig2.pdf}}
\subfile{sub/deep.tex}
\end{document}
\input{ignored-after.tex}
"""

SUBFILE_DEEP_TEX = r"""\documentclass[../../main.tex]{subfiles}
\begin{document}
Deep \includegraphics{deep.pdf}
\end{document}
"""

SUBFILE_CH2_TEX = r"""\documentclass[../main.tex]{subfiles}
\begin {document} % Spaces and comments are allowed.
Chapter two.
\end{document}
"""

SUBFILE_EXPECTED = r"""\documentclass{article}
\usepackage{graphicx}
\usepackage{subfiles}
\begin{document}
\begingroup
Chapter one.
Section.
\includegraphics{../chap/fig.pdf}
\lstinputlisting{../chap/code.py}
\includegraphics{../chap/fig2.pdf}
\begingroup
Deep \includegraphics{../chap/sub/deep.pdf}
\endgroup
\endgroup
\begingroup
\clearpage
Chapter two.
\clearpage
\endgroup
\end{document}
"""


def _write_files(root: Path, files: dict[str, str]):
    for filename, contents in files.items():
        (root / filename).parent.makedirs_p()
        (root / filename).write_text(contents, encoding="utf-8")


def test_latex_flat_subfile(path_tmp: Path):
    r"""A `\subfile` is replaced by the body of the subfile in a group, as in LaTeX."""
    _write_files(
        path_tmp,
        {
            "main.tex": SUBFILE_MAIN_TEX,
            "chap/ch1.tex": SUBFILE_CH1_TEX,
            "chap/sec.tex": "Section.\n",
            "chap/sub/deep.tex": SUBFILE_DEEP_TEX,
            "chap/ch2.v2.tex": SUBFILE_CH2_TEX,
        },
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [
        path_tmp / "chap/ch1.tex",
        path_tmp / "chap/sec.tex",
        path_tmp / "chap/sub/deep.tex",
        path_tmp / "chap/ch2.v2.tex",
    ]
    assert (path_tmp / "flat/main.tex").read_text(encoding="utf-8") == SUBFILE_EXPECTED


@pytest.mark.parametrize(
    ("subfile", "message"),
    [
        (
            "Text\n\\documentclass[main.tex]{subfiles}\n",
            r"Could not flatten 'Text' on line 1 of '{sub}', "
            r"because a subfile must start with \documentclass.",
        ),
        ("% Only a comment\n", r"Could not flatten '{sub}', because it has no \documentclass."),
        (
            "\\documentclass[main.tex]{subfiles}\nText\n",
            r"Could not flatten '{sub}', because it has no \begin{{document}}.",
        ),
        (
            "\\documentclass[main.tex]{subfiles}\n\\begin{document}\nText\n",
            r"Could not flatten '{sub}', because it has no \end{{document}}.",
        ),
        (
            "\\documentclass[main.tex]{subfiles}\\begin{document}\n",
            r"Could not parse '\documentclass[main.tex]{{subfiles}}\begin{{document}}' "
            "on line 1 of '{sub}'.",
        ),
        (
            "\\documentclass[main.tex]{subfiles}\n\\begin{document}Text\n",
            r"Could not parse '\begin{{document}}Text' on line 2 of '{sub}'.",
        ),
        (
            "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\end{document} Text\n",
            r"Could not parse '\end{{document}}Text' on line 3 of '{sub}'.",
        ),
        (
            "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\subfileinclude{ch.tex}\n"
            "\\end{document}\n",
            r"Could not flatten '\subfileinclude{{ch.tex}}' on line 3 of '{sub}', "
            r"because \include cannot be nested.",
        ),
    ],
)
def test_latex_flat_subfile_error(path_tmp: Path, subfile: str, message: str):
    r"""A subfile that cannot be flattened faithfully is an error."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\subfileinclude{sub.tex}\n",
            "sub.tex": subfile,
            "ch.tex": "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\end{document}\n",
        },
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == message.format(sub=path_tmp / "sub.tex")


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (
            r"\documentclass[../main.tex]{subfiles}",
            r"Could not flatten '\documentclass[../main.tex]{{subfiles}}' on line 1 of '{main}', "
            "because a subfile cannot be flattened on its own. Flatten its main file instead.",
        ),
        (
            r"\usepackage[v1]{subfiles}",
            r"Could not flatten '\usepackage[v1]{{subfiles}}' on line 1 of '{main}', "
            "because the option v1 of the subfiles package is not supported.",
        ),
        (
            r"\subfile{missing.tex}",
            "Could not locate the input file '{root}/missing.tex' on line 1 of '{main}'.",
        ),
        (
            r"\subfile{sub.tex} extra",
            r"Could not parse '\subfile{{sub.tex}}extra' on line 1 of '{main}'.",
        ),
    ],
)
def test_latex_flat_subfile_main_error(path_tmp: Path, line: str, message: str):
    (path_tmp / "main.tex").write_text(f"{line}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == message.format(root=path_tmp, main=path_tmp / "main.tex")


def test_rewrite_line_subfix():
    r"""A `\subfix` path is relative to the subfile, also inside a command that is rewritten."""
    line = r"\includegraphics{\subfix{a.pdf}} \input{\subfix{b.tex}} \includegraphics{c.pdf}"
    expected = r"\includegraphics{../sub/a.pdf} \input{../sub/b.tex} \includegraphics{../sub/c.pdf}"
    assert rewrite_line(line, Path("sub"), "flat") == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (r"\includegraphics{{fig.v2}.pdf}", r"\includegraphics{../sub/{fig.v2}.pdf}"),
        (r"\includegraphics{\jobname-fig}", r"\includegraphics{../sub/\jobname-fig}"),
        (r"\subfix{\jobname.py}", r"../sub/\jobname.py"),
        (r"\bibliography{\jobname,refs}", r"\bibliography{../sub/\jobname,../sub/refs}"),
    ],
)
def test_rewrite_line_braces_macros(line: str, expected: str):
    r"""Braces and macros in a path are kept."""
    assert rewrite_line(line, Path("sub"), "flat") == expected


IMPORT_MAIN_TEX = r"""\begin{document}
\import{a/}{outer.tex}
\subincludefrom*{a/}{ch.v2.tex}
\end{document}
"""

IMPORT_OUTER_TEX = r"""Outer \includegraphics{outer-fig.pdf}
\import{b/}{x.tex}
\subimport*{c/}{y.tex}
\inputfrom{b/}{x.tex}
\subinputfrom{c/}{y.tex}
\input{z.tex}
"""

IMPORT_EXPECTED = r"""\begin{document}
Outer \includegraphics{../a/outer-fig.pdf}
X \includegraphics{../a/b/x-fig.pdf}
Y \includegraphics{../a/c/y-fig.pdf}
Z
X \includegraphics{../a/b/x-fig.pdf}
Y \includegraphics{../a/c/y-fig.pdf}
Z
Z in a
\clearpage
Chapter \includegraphics{../a/ch-fig.pdf}
\clearpage
\end{document}
"""


def test_latex_flat_import(path_tmp: Path):
    r"""The commands of the `import` package change the root directory of the included file."""
    _write_files(
        path_tmp,
        {
            "main.tex": IMPORT_MAIN_TEX,
            "a/outer.tex": IMPORT_OUTER_TEX,
            "a/b/x.tex": "X \\includegraphics{x-fig.pdf}\n",
            "a/c/y.tex": "Y \\includegraphics{y-fig.pdf}\n\\input{z.tex}\n",
            "a/c/z.tex": "Z\n",
            "a/z.tex": "Z in a\n",
            "a/ch.v2.tex": "Chapter \\includegraphics{ch-fig.pdf}\n",
        },
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [
        path_tmp / "a/outer.tex",
        path_tmp / "a/b/x.tex",
        path_tmp / "a/c/y.tex",
        path_tmp / "a/c/z.tex",
        path_tmp / "a/b/x.tex",
        path_tmp / "a/c/y.tex",
        path_tmp / "a/c/z.tex",
        path_tmp / "a/z.tex",
        path_tmp / "a/ch.v2.tex",
    ]
    assert (path_tmp / "flat/main.tex").read_text(encoding="utf-8") == IMPORT_EXPECTED


@pytest.mark.parametrize(
    ("main", "expected"),
    [
        # Without the `subfiles` package, BibTeX reads the files relative to the main file.
        ("\\import{chap/}{ch.tex}\n", "../refs.bib"),
        ("\\subimport{chap/}{ch.tex}\n", "../refs.bib"),
        ("\\input{chap/ch.tex}\n", "../refs.bib"),
        # The `subfiles` package makes them relative to the root directory of the source.
        ("\\usepackage{subfiles}\n\\subimport{chap/}{ch.tex}\n", "../chap/refs.bib"),
        ("\\input{pre.tex}\n\\subimport{chap/}{ch.tex}\n", "../chap/refs.bib"),
        ("\\usepackage{subfiles}\n\\input{chap/ch.tex}\n", "../refs.bib"),
    ],
)
def test_latex_flat_bibliography_root(path_tmp: Path, main: str, expected: str):
    r"""The files of `\bibliography` follow the import directory only with `subfiles`."""
    _write_files(
        path_tmp,
        {
            "main.tex": main,
            "pre.tex": "\\RequirePackage{subfiles}\n",
            "chap/ch.tex": "\\bibliography{refs.bib, /abs/refs.bib}\n",
        },
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    flat = (path_tmp / "flat/main.tex").read_text(encoding="utf-8")
    assert f"\\bibliography{{{expected},/abs/refs.bib}}\n" in flat


def test_latex_flat_bibliography_subfile(path_tmp: Path):
    r"""The files of `\bibliography` in a subfile are relative to the directory of the subfile."""
    _write_files(
        path_tmp,
        {
            "main.tex": (
                "\\documentclass{article}\n\\usepackage{subfiles}\n"
                "\\begin{document}\n\\subfile{chap/ch.tex}\n\\end{document}\n"
            ),
            "chap/ch.tex": (
                "\\documentclass[../main.tex]{subfiles}\n\\begin{document}\n"
                "\\bibliography{refs.bib}\n\\end{document}\n"
            ),
        },
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    flat = (path_tmp / "flat/main.tex").read_text(encoding="utf-8")
    assert "\\bibliography{../chap/refs.bib}\n" in flat


@pytest.mark.parametrize("command", [r"\includefrom", r"\subincludefrom"])
def test_latex_flat_includefrom_nested(path_tmp: Path, command: str):
    r"""An `\includefrom` in a file included with `\include` is an error, as in LaTeX."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\include{ch1.tex}\n",
            "ch1.tex": f"{command}{{sub/}}{{ch2}}\n",
            "sub/ch2.tex": "Chapter two.\n",
        },
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == (
        f"Could not flatten '{command}{{sub/}}{{ch2}}' on line 1 of '{path_tmp / 'ch1.tex'}', "
        r"because \include cannot be nested."
    )


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (
            r"\subimport{sub/}{missing.tex}",
            "Could not locate the input file '{root}/sub/missing.tex' on line 1",
        ),
        (
            r"\subimport{sub/}{a.tex} extra",
            r"Could not parse '\subimport{{sub/}}{{a.tex}}extra' on line 1",
        ),
        (r"\inputfrom{sub/}", r"Could not parse '\inputfrom{{sub/}}' on line 1"),
        (
            r"Text \subimport*{sub/}{a.tex}",
            r"Could not parse 'Text\subimport*{{sub/}}{{a.tex}}' on line 1",
        ),
    ],
)
def test_latex_flat_import_error(path_tmp: Path, line: str, message: str):
    _write_files(path_tmp, {"main.tex": f"{line}\n", "sub/a.tex": "A\n"})
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == f"{message.format(root=path_tmp)} of '{path_tmp}/main.tex'."


SKIPPED_MAIN_TEX = r"""\documentclass{article}
\usepackage{comment}
\begin{document}
\begin{verbatim}
\input{example.tex} \includegraphics{fig.pdf}
50% \end{verbatim} \includegraphics{fig.pdf}
\begin{comment}
text \input{old.tex}
\end{comment}
See \verb|\includegraphics{fig.pdf}| and \includegraphics{fig.pdf}. % \includegraphics{fig.pdf}
\input{sub.tex}
\end{document}
\input{missing.tex} \includegraphics{fig.pdf}
"""

SKIPPED_SUB_TEX = r"""\begin{lstlisting}
\endinput
\end{lstlisting}
Sub \includegraphics{fig.pdf}
"""

SKIPPED_EXPECTED = r"""\documentclass{article}
\usepackage{comment}
\begin{document}
\begin{verbatim}
\input{example.tex} \includegraphics{fig.pdf}
50% \end{verbatim} \includegraphics{../fig.pdf}
\begin{comment}
text \input{old.tex}
\end{comment}
See \verb|\includegraphics{fig.pdf}| and \includegraphics{../fig.pdf}. % \includegraphics{fig.pdf}
\begin{lstlisting}
\endinput
\end{lstlisting}
Sub \includegraphics{../fig.pdf}
\end{document}
\input{missing.tex} \includegraphics{fig.pdf}
"""


def test_latex_flat_skipped_code(path_tmp: Path):
    r"""Skipped blocks, `\verb`, comments and the code after `\end{document}` are not changed."""
    _write_files(path_tmp, {"main.tex": SKIPPED_MAIN_TEX, "sub.tex": SKIPPED_SUB_TEX})
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [path_tmp / "sub.tex"]
    assert (path_tmp / "flat/main.tex").read_text(encoding="utf-8") == SKIPPED_EXPECTED


def test_latex_flat_comment_without_package(path_tmp: Path):
    r"""Without the package `comment` or `verbatim`, the `comment` environment is live code."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\begin{comment}\n\\input{sub.tex}\n\\end{comment}\n",
            "sub.tex": "Sub\n",
        },
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == (
        "\\begin{comment}\nSub\n\\end{comment}\n"
    )


def test_latex_flat_end_document_included(path_tmp: Path):
    r"""After an `\end{document}` in an included file, the including files are copied unchanged."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\begin{document}\n\\input{sub.tex}\n\\input{missing.tex}\n",
            "sub.tex": "\\input{end.tex}\n\\input{missing.tex}\n",
            "end.tex": (
                "\\includegraphics{a.pdf} \\end{document} \\includegraphics{b.pdf}\n"
                "\\input{missing.tex}\n"
            ),
        },
    )
    (path_tmp / "flat").makedirs_p()
    with open(path_tmp / "flat/main.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp / "flat")
    assert error is None
    assert inp_paths == [path_tmp / "sub.tex", path_tmp / "end.tex"]
    assert (path_tmp / "flat/main.tex").read_text(encoding="utf-8") == (
        "\\begin{document}\n"
        "\\includegraphics{../a.pdf} \\end{document} \\includegraphics{b.pdf}\n"
        "\\input{missing.tex}\n"
        "\\input{missing.tex}\n\\input{missing.tex}\n"
    )


def test_latex_flat_end_document_included_by_subfile(path_tmp: Path):
    r"""An `\end{document}` in a file included by a subfile cannot be flattened."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\begin{document}\n\\subfile{sub.tex}\n\\end{document}\n",
            "sub.tex": (
                "\\documentclass[main.tex]{subfiles}\n\\begin{document}\n\\input{end.tex}\n"
                "\\end{document}\n"
            ),
            "end.tex": "End \\end{document} Rest\n",
        },
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == (
        f"Could not flatten 'End\\end{{document}}' on line 1 of '{path_tmp}/end.tex', "
        "because the subfiles package may let \\end{document} end only this file."
    )
    assert inp_paths == [path_tmp / "sub.tex", path_tmp / "end.tex"]


@pytest.mark.parametrize(
    "line",
    [r"\verb|x| \input{sub.tex}", r"\input{sub.tex} \verb|x|"],
)
def test_latex_flat_inclusion_with_verb(path_tmp: Path, line: str):
    r"""An inclusion command with `\verb` on the same line cannot be flattened."""
    _write_files(path_tmp, {"main.tex": f"{line}\n", "sub.tex": "Sub\n"})
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == rf"Could not parse '\input{{sub.tex}}' on line 1 of '{path_tmp}/main.tex'."
    assert inp_paths == []


def test_latex_flat_iffalse(path_tmp: Path):
    r"""Conditionals are not evaluated, so an `\input` in `\iffalse` is still substituted."""
    _write_files(path_tmp, {"main.tex": "\\iffalse\n\\input{sub.tex}\n\\fi\n", "sub.tex": "Sub\n"})
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == "\\iffalse\nSub\n\\fi\n"


def test_latex_flat_cycle(path_tmp: Path):
    """Sources that include each other cannot be flattened."""
    _write_files(
        path_tmp,
        {
            "main.tex": "\\input{a.tex}\n",
            "a.tex": "\\ifdefined\\aloaded\\else\\def\\aloaded{}A\n\\input{b.tex}\n\\fi\n",
            "b.tex": "B\n\\input{a.tex}\n",
        },
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == (
        f"Could not flatten '\\input{{a.tex}}' on line 2 of '{path_tmp}/b.tex', "
        f"because the included files form a cycle: '{path_tmp}/a.tex', '{path_tmp}/b.tex', "
        f"'{path_tmp}/a.tex'."
    )
    assert inp_paths == [path_tmp / "a.tex", path_tmp / "b.tex", path_tmp / "a.tex"]


def test_main_not_utf8(path_tmp: Path, capsys: pytest.CaptureFixture):
    (path_tmp / "main.tex").write_text("First line.\n\\input{table.tex}\n", encoding="utf-8")
    (path_tmp / "table.tex").write_bytes(b"\\usepackage[latin1]{inputenc}\nCaf\xe9\n")
    message = r"'.*/table\.tex' is not valid UTF-8: the byte 0xe9 on line 2, column 4"
    with raises_reported_error(capsys, "sr-flatten-latex", message):
        main([path_tmp / "main.tex", path_tmp / "flat.tex"])
    assert not (path_tmp / "flat.tex").exists()


def test_latex_flat_bom(path_tmp: Path):
    """A byte order mark is not copied, also not from a subfile, which still starts with a class."""
    (path_tmp / "main.tex").write_bytes(
        b"\xef\xbb\xbf\\documentclass{article}\n\\usepackage{subfiles}\n\\begin{document}\n"
        b"\\input{inc.tex}\n\\subfile{sub.tex}\n\\end{document}\n"
    )
    (path_tmp / "inc.tex").write_bytes(b"\xef\xbb\xbfIncluded.\n")
    (path_tmp / "sub.tex").write_bytes(
        b"\xef\xbb\xbf\\documentclass[main.tex]{subfiles}\n\\begin{document}\nSub.\n\\end{document}\n"
    )
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert inp_paths == [path_tmp / "inc.tex", path_tmp / "sub.tex"]
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == (
        "\\documentclass{article}\n\\usepackage{subfiles}\n\\begin{document}\n"
        "Included.\n\\begingroup\nSub.\n\\endgroup\n\\end{document}\n"
    )
