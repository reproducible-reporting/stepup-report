# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_tectonic."""

import subprocess

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.compile_tectonic import main, parse_makefile_rules, strip_outdir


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
# for a main file `p.tex` that reads `sub1.tex`, `sub/sub2.tex`, `../up.tex`, `img.png`
# and `/abs/absfile.tex`.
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
    workdir = path_tmp / "a"
    for name in "p.tex", "sub1.tex", "sub/sub2.tex", "../up.tex", "img.png":
        path = workdir / name
        path.parent.makedirs_p()
        path.write_text("", encoding="utf-8")
    expected = [path.removeprefix(outdir) for path in inp_paths]
    assert strip_outdir(inp_paths, outdir, workdir) == expected


def test_strip_outdir_absolute(path_tmp: Path):
    workdir = path_tmp / "a"
    workdir.makedirs_p()
    (workdir / "sub1.tex").write_text("", encoding="utf-8")
    outdir = f"{path_tmp}/o3/"
    inp_paths = ["p.tex", f"{outdir}sub1.tex", "/abs/absfile.tex"]
    assert strip_outdir(inp_paths, outdir, workdir) == ["p.tex", "sub1.tex", "/abs/absfile.tex"]


def test_strip_outdir_input_in_outdir(path_tmp: Path):
    """An input that lies in the output directory is kept when the remainder does not exist."""
    workdir = path_tmp / "a"
    workdir.makedirs_p()
    (path_tmp / "out").makedirs_p()
    (path_tmp / "out/gen.tex").write_text("", encoding="utf-8")
    # As written by Tectonic 0.17.0 for `\input{../out/gen}` with `--outdir ../out/`.
    assert strip_outdir(["../out/../out/gen.tex"], "../out/", workdir) == ["../out/gen.tex"]
    # As a version of Tectonic would write it that does not join the output directory.
    assert strip_outdir(["../out/gen.tex"], "../out/", workdir) == ["../out/gen.tex"]


def test_main_failure(monkeypatch, capsys, path_tmp: Path):
    """A failing Tectonic is reported with its exit status."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 3, "", "error: something bad happened\n")

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_ARGS", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    message = r"^tectonic failed with exit status 3\.$"
    with raises_reported_error(capsys, "sr-compile-tectonic", message):
        main([path_tmp / "doc.tex"])
