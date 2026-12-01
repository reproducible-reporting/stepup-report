# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The console scripts report a missing input file, e.g. when they are run by hand."""

import importlib
import sys

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path

# See `test_raster_pdf.py`.
skip_pymupdf = pytest.mark.skipif(
    sys.platform == "darwin", reason="Importing pymupdf in a pytest worker segfaults on macOS"
)


@pytest.mark.parametrize(
    ("module", "argv", "name", "missing"),
    [
        pytest.param(
            "add_notes_pdf",
            ["doc.pdf", "notes.pdf", "out.pdf"],
            "pdf",
            "doc.pdf",
            marks=skip_pymupdf,
        ),
        pytest.param(
            "add_notes_pdf",
            ["doc.pdf", "notes.pdf", "out.pdf"],
            "notes",
            "notes.pdf",
            marks=skip_pymupdf,
        ),
        ("sanitize_bibtex", ["refs.bib"], "bib", "refs.bib"),
        ("sanitize_bibtex", ["refs.bib", "--aux", "doc.aux"], "--aux", "doc.aux"),
        pytest.param("cat_pdf", ["a.pdf", "b.pdf", "out.pdf"], "pdfs", "b.pdf", marks=skip_pymupdf),
        ("check_hrefs", ["doc.md"], "src", "doc.md"),
        ("check_hrefs", ["doc.md", "--config", "hrefs.yaml"], "--config", "hrefs.yaml"),
        ("compile_latex", ["doc.tex"], "tex", "doc.tex"),
        ("compile_tectonic", ["doc.tex"], "tex", "doc.tex"),
        ("compile_typst", ["doc.typ"], "typ", "doc.typ"),
        ("convert_inkscape", ["fig.svg"], "svg", "fig.svg"),
        ("convert_markdown", ["doc.md"], "markdown", "doc.md"),
        ("convert_markdown", ["doc.md", "--css", "style.css"], "--css", "style.css"),
        ("convert_weasyprint", ["doc.html"], "html", "doc.html"),
        ("diff_latex", ["old.tex", "new.tex", "diff.tex"], "old", "old.tex"),
        ("diff_latex", ["old.tex", "new.tex", "diff.tex"], "new", "new.tex"),
        ("flatten_latex", ["doc.tex"], "tex", "doc.tex"),
        pytest.param("nup_pdf", ["doc.pdf", "out.pdf"], "pdf", "doc.pdf", marks=skip_pymupdf),
        pytest.param("raster_pdf", ["doc.pdf", "out.pdf"], "pdf", "doc.pdf", marks=skip_pymupdf),
        ("unplot", ["plot.svg"], "svg", "plot.svg"),
    ],
)
def test_missing_input(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    argv: list[str],
    name: str,
    missing: str,
):
    """The message names the argument and the file, and nothing is written."""
    monkeypatch.chdir(path_tmp)
    # The inputs that come before the missing one exist.
    for path in argv[: argv.index(missing)]:
        if not path.startswith("-"):
            Path(path).write_text("", encoding="utf-8")
    existing = sorted(path_tmp.iterdir())
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(
        capsys, main.prog, f"^`{name}` must be an existing file, got {missing}\\."
    ):
        main(argv)
    assert sorted(path_tmp.iterdir()) == existing


def test_sanitize_bibtex_missing_config(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, path_tmp: Path
):
    """The configuration file is loaded while the arguments are parsed, so it is checked there."""
    monkeypatch.chdir(path_tmp)
    Path("refs.bib").write_text("", encoding="utf-8")
    main = importlib.import_module("stepup.report.sanitize_bibtex").main
    with pytest.raises(SystemExit) as exc_info:
        main(["refs.bib", "--config", "bibsane.yaml"])
    assert exc_info.value.code == 2
    message = "sr-sanitize-bibtex: error: `--config` must be an existing file, got bibsane.yaml.\n"
    assert capsys.readouterr().err.endswith(message)
