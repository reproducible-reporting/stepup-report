# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The console scripts create the directory of their output, e.g. when they are run by hand."""

import importlib
import shlex
import subprocess

import pymupdf
import pytest
from conftest import has_weasyprint_libraries, raises_reported_error

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.output_files import prepare_output, report_write_error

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
    """Stand in for latexdiff and Typst, which write nothing."""
    return subprocess.CompletedProcess(
        shlex.split(command), 0, b"" if "latexdiff" in command else "", ""
    )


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
    monkeypatch.setattr("stepup.report.diff_latex.run_subprocess", fake_run_subprocess)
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
    """An output that cannot be written is reported, also when PyMuPDF writes it."""
    monkeypatch.chdir(path_tmp)
    monkeypatch.setattr("stepup.report.diff_latex.run_subprocess", fake_run_subprocess)
    make_inputs(path_tmp)
    Path("sub").write_text("", encoding="utf-8")
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(
        capsys, main.prog, f"^Could not write {path_out}: .*Not a directory"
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
    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT_ARGS", "")
    make_inputs(path_tmp)
    importlib.import_module(f"stepup.report.{module}").main(argv)
    assert Path("sub").is_dir()


def test_prepare_output_nested(path_tmp: Path):
    prepare_output(path_tmp / "a/b/out.txt")
    assert (path_tmp / "a/b").is_dir()
    prepare_output(path_tmp / "a/b/out.txt")


def test_prepare_output_error(path_tmp: Path):
    (path_tmp / "file").write_text("", encoding="utf-8")
    path_out = path_tmp / "file/sub/out.txt"
    with pytest.raises(ReportedError, match=r"^Could not write .*out\.txt: Not a directory$"):
        prepare_output(path_out)


def test_report_write_error_other_types():
    match = r"^Could not write out\.txt: broken$"
    with (
        pytest.raises(ReportedError, match=match) as exc_info,
        report_write_error("out.txt", ValueError),
    ):
        raise ValueError("broken")
    assert isinstance(exc_info.value.__cause__, ValueError)
    with pytest.raises(TypeError), report_write_error("out.txt", ValueError):
        raise TypeError("not reported")
