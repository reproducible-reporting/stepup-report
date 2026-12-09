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
\input{table}
\includegraphics{smile}\cite{knuth:1984}
\import{sub}{foo.tex}
\end{document}
"""

TABLE_TEX = "This is a table.\n"

FOO_TEX = r"""This is a foo.
\includegraphics[width=5cm]{smile.pdf}
\thebibliography{references}
\input{other.tex}
"""

OTHER_TEX = "Another line.\n"

EXPECTED = r"""
\begin{document}
This is a table.
\includegraphics{../smile}\cite{knuth:1984}
This is a foo.
\includegraphics[width=5cm]{../sub/smile.pdf}
\thebibliography{../sub/references}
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
    (path_tmp / "main.tex").write_text("First line.\n\\input{table}", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, inp_paths = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error is None
    assert inp_paths == [path_tmp / "table.tex"]
    assert (path_tmp / "flat.tex").read_text(encoding="utf-8") == "First line.\n" + TABLE_TEX


def test_latex_flat_escaped_percent(path_tmp):
    r"""An escaped percent sign does not hide an `\input` after it."""
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    (path_tmp / "main.tex").write_text("50\\% of \\input{table}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == rf"Could not parse '50\%of\input{{table}}' on line 1 of '{path_tmp}/main.tex'."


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
        (r"\input{missing}", "Could not locate the input file '{root}/missing.tex' on line 2"),
        (r"\input{table} extra", r"Could not parse '\input{{table}}extra' on line 2"),
        (r"\import{sub}", r"Could not parse '\import{{sub}}' on line 2"),
    ],
)
def test_latex_flat_error(path_tmp: Path, line: str, message: str):
    (path_tmp / "table.tex").write_text(TABLE_TEX, encoding="utf-8")
    (path_tmp / "main.tex").write_text(f"First line.\n{line}\n", encoding="utf-8")
    with open(path_tmp / "flat.tex", "w", encoding="utf-8", newline="\n") as fh:
        error, _ = flatten_latex(path_tmp / "main.tex", fh, path_tmp)
    assert error == f"{message.format(root=path_tmp)} of '{path_tmp}/main.tex'."


def test_main_error(path_tmp: Path, capsys: pytest.CaptureFixture):
    (path_tmp / "main.tex").write_text("First line.\n\\input{table} extra\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-flatten-latex", "Could not parse .* on line 2 of"):
        main([path_tmp / "main.tex", path_tmp / "flat.tex"])
    assert not (path_tmp / "flat.tex").exists()
