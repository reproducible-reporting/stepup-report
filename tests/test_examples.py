# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Run examples."""

import re
import shutil
import subprocess

import pytest
from conftest import has_weasyprint_libraries

from stepup.core.path import Path
from stepup.core.pytest import EXAMPLE_TIMEOUT_MARK, run_example

pytestmark = EXAMPLE_TIMEOUT_MARK


@pytest.mark.parametrize(
    "name",
    [
        "add_notes_pdf",
        "sanitize_bibtex_other",
        "sanitize_bibtex_same",
        "cat_pdf",
        "check_hrefs_html",
        "check_hrefs_md",
        "convert_markdown",
        pytest.param("convert_markdown_concurrency", marks=pytest.mark.heavy),
        "copy_latex_with_deps",
        "flatten_latex",
        "flatten_latex_subdir",
        "nup_pdf",
        "rasterize_pdf",
        "unplot",
    ],
)
@pytest.mark.asyncio
async def test_example(path_tmp, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


@pytest.mark.skipif(not has_weasyprint_libraries(), reason="No libraries for WeasyPrint")
@pytest.mark.parametrize(
    "name",
    [
        "convert_weasyprint",
        "convert_weasyprint_args",
        "convert_weasyprint_built",
        "convert_weasyprint_indirect",
    ],
)
@pytest.mark.asyncio
async def test_weasyprint_example(path_tmp: Path, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


def has_texlive_2026():
    if not shutil.which("lualatex"):
        return False
    if not shutil.which("pdflatex"):
        return False
    if not shutil.which("xelatex"):
        return False
    if not shutil.which("bibtex"):
        return False
    if not shutil.which("latexdiff"):
        return False
    cp = subprocess.run(
        ["latex", "--version"],
        stdout=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        text=True,
    )
    match = re.search(r"TeX Live (?P<year>\d\d\d\d)", cp.stdout)
    if match is None:
        return False
    return match.group("year") == "2026"


@pytest.mark.skipif(not has_texlive_2026(), reason="No TeX Live 2026")
@pytest.mark.parametrize(
    "name",
    [
        "check_hrefs_pdf",
        "diff_latex",
        pytest.param(
            "diff_latex_executable",
            # The wrapper script only runs as a program with permission bits.
            marks=pytest.mark.requires_file_modes,
        ),
        "compile_lualatex_simple",
        "compile_pdflatex_args",
        "compile_pdflatex_bbl",
        "compile_pdflatex_bibtex",
        "compile_pdflatex_bibtex_generated",
        "compile_pdflatex_bibtex_include",
        "compile_pdflatex_bst",
        "compile_pdflatex_error_rerun",
        pytest.param(
            "compile_pdflatex_executable",
            # The wrapper scripts only run as programs with permission bits.
            marks=pytest.mark.requires_file_modes,
        ),
        "compile_pdflatex_import",
        "compile_pdflatex_include",
        "compile_pdflatex_include_rerun",
        "compile_pdflatex_includeonly",
        "compile_pdflatex_input",
        "compile_pdflatex_shell_escape",
        "compile_pdflatex_subdir",
        "compile_pdflatex_xr",
        "compile_xelatex_input",
    ],
)
@pytest.mark.asyncio
async def test_latex_example(path_tmp: Path, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


def has_tectonic_0_17_x():
    if not shutil.which("tectonic"):
        return False
    cp = subprocess.run(
        ["tectonic", "--version"],
        stdout=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        text=True,
    )
    return cp.stdout.split()[-1].startswith("0.17.")


@pytest.mark.skipif(not has_tectonic_0_17_x(), reason="No Tectonic 0.17.x")
@pytest.mark.parametrize(
    "name",
    [
        "compile_tectonic_bbl",
        "compile_tectonic_bibtex",
        pytest.param(
            "compile_tectonic_executable",
            # The wrapper script for Tectonic only runs as a program with permission bits.
            marks=pytest.mark.requires_file_modes,
        ),
        "compile_tectonic_import",
        "compile_tectonic_input",
        "compile_tectonic_outdir",
        "compile_tectonic_subdir",
    ],
)
@pytest.mark.asyncio
async def test_tectonic_example(path_tmp: Path, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


@pytest.mark.skipif(not shutil.which("inkscape"), reason="No Inkscape")
@pytest.mark.parametrize(
    "name",
    [
        "convert_inkscape",
        pytest.param("convert_inkscape_concurrency", marks=pytest.mark.heavy),
        pytest.param(
            "convert_inkscape_executable",
            # The wrapper script only runs as a program with permission bits.
            marks=pytest.mark.requires_file_modes,
        ),
    ],
)
@pytest.mark.asyncio
async def test_inkscape_example(path_tmp: Path, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


def has_typst_0_15():
    if not shutil.which("typst"):
        return False
    cp = subprocess.run(
        ["typst", "--version"],
        stdout=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        text=True,
    )
    return cp.stdout.split()[1].startswith("0.15.")


@pytest.mark.skipif(not has_typst_0_15(), reason="No Typst 0.15.x")
@pytest.mark.parametrize(
    "name",
    [
        "compile_typst_args",
        "compile_typst_deps",
        "compile_typst_deps_error",
        "compile_typst_error",
        pytest.param(
            "compile_typst_executable",
            # The wrapper script only runs as a program with permission bits.
            marks=pytest.mark.requires_file_modes,
        ),
        "compile_typst_external",
        "compile_typst_html",
        "compile_typst_png",
        "compile_typst_png_multi",
        "compile_typst_relpath",
        "compile_typst_root",
        "compile_typst_simple",
        "compile_typst_svg",
        "compile_typst_svg_deps",
        "compile_typst_svg_multi",
        "compile_typst_sys_input_paths",
        "compile_typst_sys_inputs",
        "compile_typst_sys_inputs_json",
        "compile_typst_tile",
        "compile_typst_workdir_root",
    ],
)
@pytest.mark.asyncio
async def test_typst_example(path_tmp: Path, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)


@pytest.mark.skipif(not has_weasyprint_libraries(), reason="No libraries for WeasyPrint")
@pytest.mark.skipif(not has_typst_0_15(), reason="No Typst 0.15.x")
@pytest.mark.asyncio
async def test_weasyprint_typst_example(path_tmp: Path):
    await run_example(Path("tests/examples/convert_weasyprint_typst"), path_tmp)
