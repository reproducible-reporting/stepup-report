# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_typst."""

import os
import shlex
import subprocess
import sys

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.path import Path
from stepup.report.compile_typst import main
from stepup.report.tool_env import TYPST_ENV_VARS


@pytest.mark.parametrize(
    ("name_out", "option"),
    [("doc.png", "--ppi=144"), ("doc.PNG", "--ppi=144"), ("doc.Html", "--features=html")],
)
def test_main_format_options(monkeypatch, path_tmp: Path, name_out: str, option: str):
    """The options of an output format are passed whatever the case of its extension."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    for name in "TYPST", "TYPST_ARGS", "TYPST_KEEP_DEPS", "TYPST_RESOLUTION":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "Doc.TYP").write_text("", encoding="utf-8")
    main([path_tmp / "Doc.TYP", path_tmp / name_out])
    (argv,) = commands
    assert option in argv


@pytest.mark.parametrize(
    ("option", "extra"),
    [([], ["--font-path", "env fonts"]), (["--typst-args="], []), (["--typst-args=-X"], ["-X"])],
)
def test_main_typst_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted `--typst-args` falls back to the variable, while an empty one adds nothing."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    for name in "TYPST", "TYPST_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    monkeypatch.setenv("STEPUP_REPORT_TYPST_ARGS", "--font-path 'env fonts'")
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    main([path_tmp / "doc.typ", *option])
    (argv,) = commands
    assert argv[3 : argv.index("--deps")] == extra


def test_main_env_deps(monkeypatch, capsys, path_tmp: Path):
    """The step depends on the variables of Typst, also when Typst fails."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.compile_typst")

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    for name in "TYPST", "TYPST_ARGS", "TYPST_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-typst", "exit status 1"):
        main([path_tmp / "doc.typ"])
    assert sorted(amended_env) == sorted(TYPST_ENV_VARS)


@pytest.mark.parametrize("value", ["0", "-5", "high"])
def test_main_invalid_env_resolution(monkeypatch, capsys, path_tmp: Path, value: str):
    commands = []
    monkeypatch.setattr(
        "stepup.report.compile_typst.run_subprocess",
        lambda command, check: commands.append(command),
    )
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    monkeypatch.setenv("STEPUP_REPORT_TYPST_RESOLUTION", value)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-typst", "STEPUP_REPORT_TYPST_RESOLUTION"):
        main([path_tmp / "doc.typ", path_tmp / "doc.png"])
    assert commands == []


def test_main_failure(monkeypatch, capsys, path_tmp: Path):
    """A failing Typst is reported with its exit status."""

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 2, "", "error: unknown variable\n")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    for name in "TYPST", "TYPST_ARGS", "TYPST_KEEP_DEPS":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-typst", r"^typst failed with exit status 2\.$"):
        main([path_tmp / "doc.typ"])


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
        path_deps = Path(argv[argv.index("--deps") + 1])
        path_deps.write_bytes(b'{"inputs": ["' + os.fsencode(path_tmp) + b'/caf\xe9.typ"]}')
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.amend", fake_amend)
    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    for name in "TYPST", "TYPST_ARGS", "TYPST_KEEP_DEPS", "TYPST_RESOLUTION":
        monkeypatch.delenv(f"STEPUP_REPORT_{name}", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    (path_tmp / os.fsdecode(b"caf\xe9.typ")).write_text("", encoding="utf-8")
    main([path_tmp / "doc.typ"])
    assert amended_inp == [Path(os.fsdecode(b"caf\xe9.typ"))]
