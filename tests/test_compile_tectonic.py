# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_tectonic."""

import subprocess

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.compile_tectonic import (
    find_missing_inputs,
    main,
    parse_makefile_rules,
    strip_outdir,
)


@pytest.mark.parametrize(
    ("text", "out_paths", "inp_paths"),
    [
        (
            "paper.pdf : paper.tex \\\n  generated.tex \\\n  smile.pdf\n",
            ["paper.pdf"],
            ["paper.tex", "generated.tex", "smile.pdf"],
        ),
        ("../out\\paper.pdf : paper.tex\n", ["../out\\paper.pdf"], ["paper.tex"]),
        (
            "C:\\work\\out\\paper.pdf : paper.tex \\\n  C:\\work\\out\\smile.pdf\n",
            ["C:\\work\\out\\paper.pdf"],
            ["paper.tex", "C:\\work\\out\\smile.pdf"],
        ),
        (": paper.tex\n", [], ["paper.tex"]),
    ],
)
def test_parse_makefile_rules(text: str, out_paths: list[str], inp_paths: list[str]):
    assert parse_makefile_rules(text) == (out_paths, inp_paths)


# Inputs written by Tectonic 0.17.0 with `--makefile-rules` and the given `--outdir`,
# for a main file `p.tex`, given as such on the command line,
# that reads `sub1.tex`, `sub/sub2.tex`, `../up.tex`, `img.png` and `/abs/absfile.tex`.
@pytest.mark.parametrize(
    ("outdir", "inp_paths"),
    [
        (
            "out/",
            [
                "p.tex",
                "/abs/absfile.tex",
                "out/img.png",
                "out/sub/sub2.tex",
                "out/sub1.tex",
                "out/../up.tex",
            ],
        ),
        (
            "../o2/",
            [
                "p.tex",
                "../o2/../up.tex",
                "/abs/absfile.tex",
                "../o2/sub1.tex",
                "../o2/img.png",
                "../o2/sub/sub2.tex",
            ],
        ),
        (
            "./",
            [
                "p.tex",
                "./../up.tex",
                "./img.png",
                "/abs/absfile.tex",
                "./sub1.tex",
                "./sub/sub2.tex",
            ],
        ),
    ],
)
def test_strip_outdir(path_tmp: Path, outdir: str, inp_paths: list[str]):
    srcdir = path_tmp / "a"
    for name in "p.tex", "sub1.tex", "sub/sub2.tex", "../up.tex", "img.png":
        path = srcdir / name
        path.parent.makedirs_p()
        path.write_text("", encoding="utf-8")
    expected = [
        (srcdir / path.removeprefix(outdir)).normpath() if path.startswith(outdir) else path
        for path in inp_paths
    ]
    assert strip_outdir(inp_paths, outdir, srcdir) == expected


def test_strip_outdir_absolute(path_tmp: Path):
    srcdir = path_tmp / "a"
    srcdir.makedirs_p()
    (srcdir / "sub1.tex").write_text("", encoding="utf-8")
    outdir = f"{path_tmp}/o3/"
    inp_paths = ["p.tex", f"{outdir}sub1.tex", "/abs/absfile.tex"]
    expected = ["p.tex", srcdir / "sub1.tex", "/abs/absfile.tex"]
    assert strip_outdir(inp_paths, outdir, srcdir) == expected


def test_strip_outdir_input_in_outdir(path_tmp: Path):
    """An input that lies in the output directory is kept when the remainder does not exist."""
    srcdir = path_tmp / "a"
    srcdir.makedirs_p()
    (path_tmp / "out").makedirs_p()
    (path_tmp / "out/gen.tex").write_text("", encoding="utf-8")
    outdir = f"{path_tmp}/out/"
    # As written by Tectonic 0.17.0 for `\input{../out/gen}` with an absolute `--outdir`.
    inp_paths = [f"{outdir}../out/gen.tex"]
    assert strip_outdir(inp_paths, outdir, srcdir) == [path_tmp / "out/gen.tex"]
    # As a version of Tectonic would write it that does not join the output directory.
    assert strip_outdir([f"{outdir}gen.tex"], outdir, srcdir) == [f"{outdir}gen.tex"]


# Error lines written by Tectonic 0.17.0 for a missing input,
# with the main file `paper.tex` written by `test_find_missing_inputs()`.
@pytest.mark.parametrize(
    ("line", "inp_path"),
    [
        # In the main file, the source keeps its extension.
        ("error: paper.tex:3: ! LaTeX Error: File `gen.tex' not found.", "gen.tex"),
        # Read with \input, the root directory is that of the main file.
        ("error: sub/x:2: ! LaTeX Error: File `gen.tex' not found.", "gen.tex"),
        ("error: sub/x:3: ! LaTeX Error: File `sub/inner.tex' not found.", "sub/inner.tex"),
        # Read with \import and \subimport, the root directory is the import directory.
        (
            "error: chapter/section/body:3: ! LaTeX Error: File `generated.tex' not found.",
            "chapter/section/generated.tex",
        ),
        # Read with \input in an imported file, found by the `import` package with a double slash.
        ("error: chapter//part:2: ! LaTeX Error: File `gen.tex' not found.", "chapter/gen.tex"),
        # The target of a command of the `import` package is named relative to the main file.
        (
            "error: chapter/intro:3: ! LaTeX Error: File `chapter/section/missing.tex' not found.",
            "chapter/section/missing.tex",
        ),
        (
            "error: my dir/sec//body:2: ! LaTeX Error: File `gen.tex' not found.",
            "my dir/sec/gen.tex",
        ),
        # Unknown sources and lines without a source fall back to the directory of the main file.
        ("error: unknown/file:2: ! LaTeX Error: File `gen.tex' not found.", "gen.tex"),
        ("error: ! LaTeX Error: File `gen.tex' not found.", "gen.tex"),
    ],
)
def test_find_missing_inputs(path_tmp: Path, line: str, inp_path: str):
    files = {
        "paper.tex": (
            '\\input{sub/x}\n\\import{chapter/}{intro}\n\\subimport{"my dir/sec/"}{body}\n'
        ),
        "sub/x.tex": "X.\n\\input{gen}\n\\input{sub/inner}\n",
        "chapter/intro.tex": (
            "\\subimport{section/}{body}\n\\input{part}\n\\subimport{section/}{missing}\n"
        ),
        "chapter/part.tex": "\\input{gen}\n",
        "chapter/section/body.tex": "Body.\n\n\\input{generated}\n",
        "my dir/sec/body.tex": "\\input{gen}\n",
    }
    workdir = path_tmp / "work"
    for name, text in files.items():
        path = workdir / name
        path.parent.makedirs_p()
        path.write_text(text, encoding="utf-8")
    stderr = f"error: something before\n{line}\nerror: the XeTeX engine had an error\n"
    assert find_missing_inputs(stderr, workdir / "paper.tex") == [workdir / inp_path]


def test_find_missing_inputs_none(path_tmp: Path):
    """The sources are not scanned when no input is missing."""
    assert find_missing_inputs("error: other\n", path_tmp / "does-not-exist.tex") == []


def test_main_failure(monkeypatch, capsys, path_tmp: Path):
    """A failing Tectonic is reported with its exit status."""

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 3, "", "error: something bad happened\n")

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_ARGS", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    message = r"^tectonic failed with exit status 3\.$"
    with raises_reported_error(capsys, "sr-compile-tectonic", message):
        main([path_tmp / "doc.tex"])
