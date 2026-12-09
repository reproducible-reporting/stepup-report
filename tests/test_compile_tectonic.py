# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_tectonic."""

import os
import shlex
import subprocess
import sys

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.api import track_amend
from stepup.core.path import Path
from stepup.report.compile_tectonic import (
    find_missing_inputs,
    main,
    parse_makefile_rules,
)
from stepup.report.tool_env import TECTONIC_ENV_VARS


@pytest.mark.parametrize(
    ("text", "inp_paths", "out_paths"),
    [
        (
            "paper.pdf : paper.tex \\\n  generated.tex \\\n  smile.pdf\n",
            ["paper.tex", "generated.tex", "smile.pdf"],
            ["paper.pdf"],
        ),
        ("../out\\paper.pdf : paper.tex\n", ["paper.tex"], ["../out\\paper.pdf"]),
        (
            "C:\\work\\out\\paper.pdf : paper.tex \\\n  C:\\work\\out\\smile.pdf\n",
            ["paper.tex", "C:\\work\\out\\smile.pdf"],
            ["C:\\work\\out\\paper.pdf"],
        ),
        (": paper.tex\n", ["paper.tex"], []),
    ],
)
def test_parse_makefile_rules(text: str, inp_paths: list[str], out_paths: list[str]):
    assert parse_makefile_rules(text) == (inp_paths, out_paths)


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
            "\\input{sub/x.tex}\n\\import{chapter/}{intro.tex}\n"
            '\\subimport{"my dir/sec/"}{body.tex}\n'
        ),
        "sub/x.tex": "X.\n\\input{gen.tex}\n\\input{sub/inner.tex}\n",
        "chapter/intro.tex": (
            "\\subimport{section/}{body.tex}\n\\input{part.tex}\n\\subimport{section/}{missing.tex}\n"
        ),
        "chapter/part.tex": "\\input{gen.tex}\n",
        "chapter/section/body.tex": "Body.\n\n\\input{generated.tex}\n",
        "my dir/sec/body.tex": "\\input{gen.tex}\n",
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
    for name in "TECTONIC", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    message = r"^tectonic failed with exit status 3\.$"
    with raises_reported_error(capsys, "sr-compile-tectonic", message):
        main([path_tmp / "doc.tex"])


def test_main_env_deps(monkeypatch, capsys, path_tmp: Path):
    """The step depends on the variables of Tectonic, also when Tectonic fails."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.compile_tectonic")

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 3, "", "")

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-tectonic", "exit status 3"):
        main([path_tmp / "doc.tex"])
    assert sorted(amended_env) == sorted(TECTONIC_ENV_VARS)


@pytest.mark.skipif(sys.platform != "linux", reason="File names are bytes only on Linux.")
def test_main_deps_not_utf8(monkeypatch, path_tmp: Path):
    """A file name that is not valid UTF-8 in the dependency file is kept as it is."""
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", path_tmp)
    amended_inp = []

    def fake_amend(*, inp=(), **kwargs):
        amended_inp.extend(inp)

    def fake_run_subprocess(command: str, check: bool):
        argv = shlex.split(command)
        path_dep = Path(argv[argv.index("--makefile-rules") + 1])
        path_dep.write_bytes(b"doc.pdf: " + os.fsencode(path_tmp) + b"/caf\xe9.tex\n")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_tectonic.amend", fake_amend)
    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_text("", encoding="utf-8")
    (path_tmp / os.fsdecode(b"caf\xe9.tex")).write_text("", encoding="utf-8")
    main([path_tmp / "doc.tex"])
    assert amended_inp == [Path(os.fsdecode(b"caf\xe9.tex"))]


def test_main_not_utf8(monkeypatch, capsys, path_tmp: Path):
    """A LaTeX source that is not UTF-8 is reported after the output of a failed run."""

    def fake_run_subprocess(command: str, check: bool):
        stderr = "error: sub:2: ! LaTeX Error: File `gen.tex' not found.\n"
        return subprocess.CompletedProcess(command, 1, "", stderr)

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.tex").write_bytes(b"\\input{sub.tex}\n")
    (path_tmp / "sub.tex").write_bytes(b"Caf\xe9\n\\input{gen.tex}\n")
    message = r"'.*/sub\.tex' is not valid UTF-8: the byte 0xe9 on line 1, column 4"
    with raises_reported_error(capsys, "sr-compile-tectonic", message):
        main([path_tmp / "doc.tex"])


@pytest.mark.parametrize(
    ("offline", "option", "extra"),
    [
        (None, [], []),
        ("0", [], []),
        ("1", [], ["--only-cached"]),
        ("1", ["--tectonic-args=-Z search-path=x"], ["-Z", "search-path=x", "--only-cached"]),
        ("1", ["--tectonic-args=-C"], ["-C"]),
        ("1", ["--tectonic-args=--only-cached"], ["--only-cached"]),
        ("0", ["--tectonic-args=-C"], ["-C"]),
    ],
)
def test_main_offline(
    monkeypatch, path_tmp: Path, offline: str | None, option: list[str], extra: list[str]
):
    """Offline, Tectonic only uses cached files, and the step does not depend on the mode."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_tectonic.run_subprocess", fake_run_subprocess)
    for name in "TECTONIC", "TECTONIC_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    if offline is None:
        monkeypatch.delenv("STEPUP_BUILD_OFFLINE", raising=False)
    else:
        monkeypatch.setenv("STEPUP_BUILD_OFFLINE", offline)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("", encoding="utf-8")
    with track_amend() as tracker:
        main([path_tex, *option])
    (argv,) = commands
    assert argv[4 : argv.index("--makefile-rules")] == extra
    assert "STEPUP_BUILD_OFFLINE" not in tracker.env
