# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The console scripts create the directory of their output, e.g. when they are run by hand."""

import importlib
import re
import shlex
import subprocess

import pymupdf
import pytest
from conftest import has_weasyprint_libraries, raises_reported_error

from stepup.core.path import Path

PATH_PLOT_SVG = Path(__file__).parent / "examples/unplot/plot2.svg"


def make_inputs(path_tmp: Path):
    """Write one valid input file for each of the console scripts."""
    with pymupdf.open() as doc:
        doc.new_page(width=100, height=100)
        doc.save(path_tmp / "doc.pdf")
    PATH_PLOT_SVG.copy(path_tmp / "plot.svg")
    (path_tmp / "doc.md").write_text("# Title\n", encoding="utf-8")
    (path_tmp / "doc.html").write_text("<p>Text</p>\n", encoding="utf-8")
    (path_tmp / "doc.typ").write_text("Text\n", encoding="utf-8")
    tex = "\\documentclass{article}\n\\begin{document}\nText\n\\end{document}\n"
    for name in "doc.tex", "old.tex", "new.tex":
        (path_tmp / name).write_text(tex, encoding="utf-8")
    (path_tmp / "refs.bib").write_text(
        "@misc{key,\n  title = {Title},\n  author = {Doe, John},\n  year = {2020}\n}\n",
        encoding="utf-8",
    )


def fake_run_subprocess(command: str, **kwargs) -> subprocess.CompletedProcess:
    """Stand in for latexdiff, Typst and Inkscape.

    Only the fake Inkscape writes its output, where the real one would write it,
    so that a missing directory makes it fail.
    """
    argv = shlex.split(command)
    for arg in argv:
        if arg.startswith("--export-filename="):
            with open(arg.removeprefix("--export-filename="), "w", encoding="utf-8") as fh:
                fh.write("fake")
    return subprocess.CompletedProcess(argv, 0, b"" if "latexdiff" in command else "", "")


def patch_tools(monkeypatch: pytest.MonkeyPatch):
    """Replace the external tools in the console scripts by `fake_run_subprocess()`."""
    for module in "convert_inkscape", "compile_typst", "diff_latex":
        monkeypatch.setattr(f"stepup.report.{module}.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_INKSCAPE", raising=False)


CASES = [
    pytest.param("add_notes_pdf", ["doc.pdf", "doc.pdf", "sub/out.pdf"], "sub/out.pdf"),
    pytest.param("cat_pdf", ["doc.pdf", "sub/out.pdf"], "sub/out.pdf"),
    pytest.param("nup_pdf", ["doc.pdf", "sub/out.pdf"], "sub/out.pdf"),
    pytest.param(
        "rasterize_pdf", ["doc.pdf", "sub/out.pdf"], "sub/out.pdf", id="rasterize_pdf-pdf"
    ),
    pytest.param(
        "rasterize_pdf", ["doc.pdf", "sub/out.png"], "sub/out.png", id="rasterize_pdf-png"
    ),
    pytest.param("unplot", ["plot.svg", "sub/out.json"], "sub/out.json"),
    pytest.param("convert_inkscape", ["plot.svg", "sub/out.pdf"], "sub/out.pdf"),
    pytest.param("convert_markdown", ["doc.md", "sub/out.html"], "sub/out.html"),
    pytest.param("diff_latex", ["old.tex", "new.tex", "sub/out.tex"], "sub/out.tex"),
    pytest.param("flatten_latex", ["doc.tex", "sub/"], "sub/doc.tex"),
    pytest.param("sanitize_bibtex", ["refs.bib", "sub/out.bib"], "sub/out.bib"),
]


@pytest.mark.parametrize(("module", "argv", "path_out"), CASES)
def test_missing_directory(
    monkeypatch: pytest.MonkeyPatch, path_tmp: Path, module: str, argv: list[str], path_out: str
):
    """The directory of the output is created, as StepUp does in a step."""
    monkeypatch.chdir(path_tmp)
    patch_tools(monkeypatch)
    make_inputs(path_tmp)
    importlib.import_module(f"stepup.report.{module}").main(argv)
    assert Path(path_out).is_file()


@pytest.mark.parametrize(("module", "argv", "path_out"), CASES)
def test_not_a_directory(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    argv: list[str],
    path_out: str,
):
    """A file in the place of the output directory is reported, with the same message everywhere.

    The message names the file, which the operating system does not do on every platform.
    """
    monkeypatch.chdir(path_tmp)
    patch_tools(monkeypatch)
    make_inputs(path_tmp)
    Path("sub").write_text("", encoding="utf-8")
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(
        capsys, main.prog, f"^Could not write {re.escape(path_out)}: Not a directory: sub$"
    ):
        main(argv)


@pytest.mark.parametrize(
    ("module", "argv"),
    [
        ("compile_typst", ["doc.typ", "sub/out.pdf"]),
        pytest.param(
            "convert_weasyprint",
            ["doc.html", "sub/out.pdf"],
            marks=pytest.mark.skipif(
                not has_weasyprint_libraries(), reason="No libraries for WeasyPrint"
            ),
        ),
    ],
)
def test_missing_directory_external(
    monkeypatch: pytest.MonkeyPatch, path_tmp: Path, module: str, argv: list[str]
):
    """The directory is created before an external tool writes the output."""
    monkeypatch.chdir(path_tmp)
    patch_tools(monkeypatch)
    make_inputs(path_tmp)
    importlib.import_module(f"stepup.report.{module}").main(argv)
    assert Path("sub").is_dir()
