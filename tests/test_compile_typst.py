# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_typst."""

import os
import re
import shlex
import subprocess
import sys

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.api import track_amend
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
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    (path_tmp / "Doc.TYP").write_text("", encoding="utf-8")
    main([path_tmp / "Doc.TYP", path_tmp / name_out])
    (argv,) = commands
    assert option in argv


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], []),
        (["--typst-args="], []),
        (["--typst-args=-X"], ["-X"]),
        (["--typst-args=--font-path 'my fonts'"], ["--font-path", "my fonts"]),
        (["--typst-args=--pages 1 --"], ["--pages", "1", "--"]),
    ],
)
def test_main_typst_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """The words of `--typst-args` are passed last to Typst, after both file names."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    main([path_tmp / "doc.typ", *option])
    (argv,) = commands
    assert argv[2:4] == [path_tmp / "doc.typ", path_tmp / "doc.pdf"]
    assert argv[argv.index("--deps-format") + 2 :] == extra


@pytest.mark.parametrize(("option", "expected"), [([], []), (["--root", "my root"], ["my root"])])
def test_main_root(monkeypatch, path_tmp: Path, option: list[str], expected: list[str]):
    """Typst receives the project root only when `--root` is given."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    main([path_tmp / "doc.typ", *option])
    (argv,) = commands
    roots = [word.removeprefix("--root=") for word in argv if word.startswith("--root")]
    assert roots == expected


@pytest.mark.parametrize(
    ("path_typ", "option", "typst_root", "path", "root", "keyval"),
    [
        ("sub/doc.typ", ["--root=."], None, "data/x.json", ".", "a=/data/x.json"),
        ("sub/doc.typ", [], ".", "data/x.json", ".", "a=/data/x.json"),
        ("sub/doc.typ", [], None, "sub/x.json", "sub", "a=/x.json"),
        ("doc.typ", [], None, "sub/x.json", ".", "a=/sub/x.json"),
    ],
)
def test_main_sys_input_paths(
    monkeypatch,
    path_tmp: Path,
    path_typ: str,
    option: list[str],
    typst_root: str | None,
    path: str,
    root: str,
    keyval: str,
):
    """Typst receives the paths relative to the project root, and the root itself."""
    commands = []

    def fake_run_subprocess(command: str, check: bool):
        commands.append(shlex.split(command))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    if typst_root is None:
        monkeypatch.delenv("TYPST_ROOT", raising=False)
    else:
        monkeypatch.setenv("TYPST_ROOT", typst_root)
    monkeypatch.chdir(path_tmp)
    Path("sub").mkdir()
    Path(path_typ).write_text("", encoding="utf-8")
    main([path_typ, "--sys-input=n=1", f"--sys-input-path=a={path}", *option])
    main([path_typ, "--sys-input=n=1", f"--sys-input-path=a={path_tmp / path}", *option])
    for argv in commands:
        assert [word for word in argv if word.startswith("--root")] == [f"--root={root}"]
        index = argv.index("--input")
        assert argv[index : index + 4] == ["--input", "n=1", "--input", keyval]


@pytest.mark.parametrize(
    ("option", "typst_root", "message"),
    [
        ([], None, "sub (the directory of the Typst source)"),
        (["--root=sub"], ".", "sub (from `--root`)"),
        ([], "sub", "sub (from `${TYPST_ROOT}`)"),
    ],
)
def test_main_sys_input_path_outside_root(
    monkeypatch,
    capsys,
    path_tmp: Path,
    option: list[str],
    typst_root: str | None,
    message: str,
):
    """A path outside the project root is rejected before Typst runs."""
    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", None)
    if typst_root is None:
        monkeypatch.delenv("TYPST_ROOT", raising=False)
    else:
        monkeypatch.setenv("TYPST_ROOT", typst_root)
    monkeypatch.chdir(path_tmp)
    Path("sub").mkdir()
    Path("sub/doc.typ").write_text("", encoding="utf-8")
    message = (
        "The path data/x.json of `--sys-input-path` 'a' is outside the project root of Typst: "
        f"{message}."
    )
    with raises_reported_error(capsys, "sr-compile-typst", f"^{re.escape(message)}$"):
        main(["sub/doc.typ", "--sys-input-path=a=data/x.json", *option])


def test_main_sys_input_path_empty_typst_root(monkeypatch, capsys, path_tmp: Path):
    """An empty `TYPST_ROOT` is rejected, as Typst does."""
    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", None)
    monkeypatch.setenv("TYPST_ROOT", "")
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    message = "The environment variable `TYPST_ROOT` must not be empty."
    with raises_reported_error(capsys, "sr-compile-typst", f"^{re.escape(message)}$"):
        main([path_tmp / "doc.typ", "--sys-input-path=a=x.json"])


def test_main_env_deps(monkeypatch, capsys, path_tmp: Path):
    """The step depends on the variables of Typst, also when Typst fails."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.compile_typst")

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-typst", "exit status 1"):
        main([path_tmp / "doc.typ"])
    assert sorted(amended_env) == sorted(TYPST_ENV_VARS)


def test_main_keep_deps(monkeypatch, path_tmp: Path):
    """With `--keep-deps`, the dependency file is kept next to the source and is an output."""
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", path_tmp)

    def fake_run_subprocess(command: str, check: bool):
        argv = shlex.split(command)
        Path(argv[argv.index("--deps") + 1]).write_text('{"inputs": []}', encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    Path("sub").mkdir()
    Path("sub/doc.typ").write_text("", encoding="utf-8")
    with track_amend() as tracker:
        main(["sub/doc.typ", "out.pdf", "--keep-deps"])
    assert Path("sub/doc.deps.json").read_text(encoding="utf-8") == '{"inputs": []}'
    assert tracker.out == {Path("sub/doc.deps.json")}


def test_main_failure(monkeypatch, capsys, path_tmp: Path):
    """A failing Typst is reported with its exit status."""

    def fake_run_subprocess(command: str, check: bool):
        return subprocess.CompletedProcess(command, 2, "", "error: unknown variable\n")

    monkeypatch.setattr("stepup.report.compile_typst.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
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
    monkeypatch.delenv("STEPUP_REPORT_TYPST", raising=False)
    (path_tmp / "doc.typ").write_text("", encoding="utf-8")
    (path_tmp / os.fsdecode(b"caf\xe9.typ")).write_text("", encoding="utf-8")
    main([path_tmp / "doc.typ"])
    assert amended_inp == [Path(os.fsdecode(b"caf\xe9.typ"))]
