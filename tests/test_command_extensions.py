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


def wrong_extension(name: str) -> str:
    """The start of the message of `check_extension()` or `make_path_out()` for `name`."""
    return f"`{name}` must have the extension "


@pytest.mark.parametrize(
    ("module", "argv", "message"),
    [
        pytest.param(
            "add_notes_pdf",
            ["doc.pdf", "notes.txt", "out.pdf"],
            wrong_extension("notes"),
            marks=skip_pymupdf,
        ),
        pytest.param("sanitize_bibtex", ["refs.txt"], wrong_extension("bib")),
        pytest.param("sanitize_bibtex", ["refs.bib", "--aux=paper.log"], wrong_extension("--aux")),
        pytest.param("sanitize_bibtex", ["refs.bib", "clean.txt"], wrong_extension("dest")),
        pytest.param(
            "cat_pdf", ["a.pdf", "b.txt", "out.pdf"], wrong_extension("pdfs"), marks=skip_pymupdf
        ),
        pytest.param("cat_pdf", ["a.pdf", "out.txt"], wrong_extension("dest"), marks=skip_pymupdf),
        pytest.param("check_hrefs", ["doc.txt"], wrong_extension("src"), marks=skip_pymupdf),
        pytest.param("compile_latex", ["paper.typ"], wrong_extension("tex")),
        pytest.param("compile_tectonic", ["paper.typ"], wrong_extension("tex")),
        pytest.param("compile_typst", ["paper.tex"], wrong_extension("typ")),
        pytest.param("compile_typst", ["paper.typ", "paper.jpg"], wrong_extension("dest")),
        pytest.param("convert_inkscape", ["fig.png"], wrong_extension("svg")),
        pytest.param("convert_inkscape", ["fig.svg", "fig.jpg"], wrong_extension("dest")),
        pytest.param("convert_markdown", ["doc.txt", "doc.html"], wrong_extension("markdown")),
        pytest.param("convert_weasyprint", ["doc.htm"], wrong_extension("html")),
        pytest.param("convert_weasyprint", ["doc.html", "doc.ps"], wrong_extension("dest")),
        pytest.param("diff_latex", ["old.txt", "new.tex", "diff.tex"], wrong_extension("old")),
        pytest.param("diff_latex", ["old.txt", "new.txt", "diff.txt"], wrong_extension("new")),
        pytest.param("diff_latex", ["old.bbl", "new.tex", "diff.tex"], wrong_extension("old")),
        pytest.param("diff_latex", ["old.tex", "new.tex", "diff.bbl"], wrong_extension("dest")),
        pytest.param("flatten_latex", ["doc.txt"], wrong_extension("tex")),
        pytest.param(
            "nup_pdf", ["doc.pdf", "out.png"], wrong_extension("dest"), marks=skip_pymupdf
        ),
        pytest.param(
            "raster_pdf", ["doc.pdf", "out.jpg"], wrong_extension("dest"), marks=skip_pymupdf
        ),
        pytest.param(
            "raster_pdf", ["doc.txt", "out.pdf"], wrong_extension("pdf"), marks=skip_pymupdf
        ),
        pytest.param(
            "raster_pdf", ["doc.txt", "out.png"], wrong_extension("pdf"), marks=skip_pymupdf
        ),
        pytest.param("unplot", ["plot.png"], wrong_extension("svg")),
        pytest.param("unplot", ["plot.svg", "plot.csv"], wrong_extension("dest")),
    ],
)
def test_main_path_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    argv: list[str],
    message: str,
):
    """A wrong extension is a usage error that names the argument, before any file is read."""
    monkeypatch.chdir(path_tmp)
    main = importlib.import_module(f"stepup.report.{module}").main
    with pytest.raises(SystemExit) as excinfo:
        main(argv)
    assert excinfo.value.code == 2
    assert f"error: {message}" in capsys.readouterr().err


@skip_pymupdf
def test_collect_hrefs_path_error():
    collect_hrefs = importlib.import_module("stepup.report.check_hrefs").collect_hrefs
    with pytest.raises(PathError, match=r"^`path_src` must have the extension "):
        collect_hrefs("doc.txt")
