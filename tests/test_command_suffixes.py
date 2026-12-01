# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The commands of StepUp Report reject a path with the wrong extension."""

import importlib
import sys

import pytest

from stepup.core.exceptions import PathError
from stepup.core.path import Path

# See `test_raster_pdf.py`.
skip_pymupdf = pytest.mark.skipif(
    sys.platform == "darwin", reason="Importing pymupdf in a pytest worker segfaults on macOS"
)


@pytest.mark.parametrize(
    ("module", "argv", "name"),
    [
        pytest.param(
            "add_notes_pdf",
            ["doc.pdf", "notes.txt", "out.pdf"],
            "path_notes",
            marks=skip_pymupdf,
        ),
        pytest.param("bibsane", ["refs.bib", "--aux=paper.log"], "--aux"),
        pytest.param("cat_pdf", ["a.pdf", "b.txt", "out.pdf"], "paths_src", marks=skip_pymupdf),
        pytest.param("cat_pdf", ["a.pdf", "out.txt"], "path_dst", marks=skip_pymupdf),
        pytest.param("compile_latex", ["paper.typ"], "path_tex"),
        pytest.param("compile_tectonic", ["paper.typ"], "path_tex"),
        pytest.param("compile_typst", ["paper.tex"], "path_typ"),
        pytest.param("compile_typst", ["paper.typ", "--out=paper.jpg"], "--out"),
        pytest.param("convert_inkscape", ["fig.svg", "fig.jpg"], "path_out"),
        pytest.param("convert_markdown", ["doc.txt", "doc.html"], "markdown"),
        pytest.param("convert_weasyprint", ["doc.html", "doc.ps"], "path_pdf"),
        pytest.param("nup_pdf", ["doc.pdf", "out.png"], "path_dst", marks=skip_pymupdf),
        pytest.param("raster_pdf", ["doc.pdf", "out.jpg"], "path_out", marks=skip_pymupdf),
        pytest.param("raster_pdf", ["doc.txt", "out.pdf"], "path_inp", marks=skip_pymupdf),
        pytest.param("raster_pdf", ["doc.txt", "out.png"], "path_inp", marks=skip_pymupdf),
    ],
)
def test_main_path_error(monkeypatch, path_tmp: Path, module: str, argv: list[str], name: str):
    """A wrong extension raises a `PathError` that names the argument, before any file is read."""
    monkeypatch.chdir(path_tmp)
    main = importlib.import_module(f"stepup.report.{module}").main
    with pytest.raises(PathError, match=f"^`{name}` must have the extension "):
        main(argv)


@skip_pymupdf
def test_collect_hrefs_path_error():
    collect_hrefs = importlib.import_module("stepup.report.check_hrefs").collect_hrefs
    with pytest.raises(PathError, match=r"^`path_src` must have the extension "):
        collect_hrefs("doc.txt")
