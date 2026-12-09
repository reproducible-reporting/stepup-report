# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.arguments and the console scripts that use it."""

import importlib
import pathlib
import re

import pytest
from conftest import raises_reported_error

from stepup.core.exceptions import ConfigError, StepUpError
from stepup.core.path import Path
from stepup.report.arguments import amend_program, format_sys_inputs, getenv_split_args, split_args


@pytest.mark.parametrize(
    ("program", "workdir", "expected"),
    [
        ("pdflatex", "sub", "pdflatex"),
        ("/usr/bin/pdflatex", "sub", "/usr/bin/pdflatex"),
        ("bin/mylatex", ".", "bin/mylatex"),
        ("./bin/mylatex", ".", "bin/mylatex"),
        ("./mylatex", ".", "./mylatex"),
        ("bin/mylatex", "sub", "../bin/mylatex"),
        ("./bin/mylatex", "sub/deeper", "../../bin/mylatex"),
        ("sub/mylatex", "sub", "./mylatex"),
        ("sub/bin/mylatex", "sub", "bin/mylatex"),
    ],
)
def test_amend_program(
    monkeypatch: pytest.MonkeyPatch, path_tmp: Path, program: str, workdir: str, expected: str
):
    """A local executable is spelled for the working directory of the subprocess."""
    monkeypatch.chdir(path_tmp)
    if "/" in program and not program.startswith("/"):
        # Outside a step, `amend()` requires the program to exist.
        Path(program).parent.makedirs_p()
        Path(program).touch()
    assert amend_program(program, workdir) == expected


@pytest.mark.parametrize(
    ("program", "expected", "inp", "env"),
    [
        ("${TOOLS}/prog", "../bin/prog", "bin/prog", {"TOOLS"}),
        ("${NAME}", "myprog", None, {"NAME"}),
        ("${ABS}/prog", "/opt/bin/prog", None, {"ABS"}),
        ("${ROOT}/bin/prog", "../../bin/prog", "../bin/prog", set()),
        ("${HERE}/bin/prog", "../step/bin/prog", "step/bin/prog", set()),
        ("bin/../prog", "../prog", "prog", set()),
        ("./prog", "../prog", "prog", set()),
    ],
)
def test_amend_program_env_vars(
    monkeypatch: pytest.MonkeyPatch,
    path_tmp: Path,
    program: str,
    expected: str,
    inp: str | None,
    env: set[str],
):
    """Variables are substituted for the current directory, before the conversion for `workdir`."""
    calls = []

    def record_amend(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr("stepup.core.api.amend", record_amend)
    monkeypatch.setattr("stepup.report.arguments.amend", record_amend)
    monkeypatch.setenv("STEPUP_ROOT", str(path_tmp))
    monkeypatch.setenv("TOOLS", "bin")
    monkeypatch.setenv("NAME", "myprog")
    monkeypatch.setenv("ABS", "/opt/bin")
    (path_tmp / "step").makedirs_p()
    monkeypatch.chdir(path_tmp / "step")
    assert amend_program(program, "sub") == expected
    assert calls == ([] if len(env) == 0 else [{"env": env}]) + (
        [] if inp is None else [{"inp": inp}]
    )


def test_amend_program_empty():
    with pytest.raises(StepUpError, match=r"^The program cannot be empty\.$"):
        amend_program("")


def test_split_args():
    assert split_args("-a 'b c'\n-d", "foo_args") == ["-a", "b c", "-d"]
    assert split_args(["-a", "b c"], "foo_args") == ["-a", "b c"]
    assert split_args(("-a", Path("b c")), "foo_args") == ("-a", "b c")
    assert split_args("", "foo_args") == []


@pytest.mark.parametrize(
    ("args", "got"),
    [
        ({"-a", "b"}, "set"),
        (frozenset(["-a"]), "frozenset"),
        (b"-a", "bytes"),
        (bytearray(b"-a"), "bytearray"),
        ({"-a": "b"}, "dict"),
        (None, "NoneType"),
        (["-a", pathlib.Path("b")], f"an item of type {type(pathlib.Path()).__name__}"),
        (("-a", 1), "an item of type int"),
    ],
)
def test_split_args_invalid_type(args: object, got: str):
    message = f"`foo_args` must be a string or a sequence of strings, got {got}"
    with pytest.raises(StepUpError, match=f"^{re.escape(message)}"):
        split_args(args, "foo_args")


def test_split_args_unbalanced_quote():
    with pytest.raises(StepUpError, match="Cannot split `foo_args` like a shell command"):
        split_args("--title=Toon's", "foo_args")


def test_format_sys_inputs():
    assert format_sys_inputs(None) == ""
    assert format_sys_inputs({}) == ""
    sys_inputs = {"n": 2, "x": 0.5, "title": "A B", "path": Path("sub/a b.txt"), "a-b": "x=y"}
    assert format_sys_inputs(sys_inputs) == "n=2 x=0.5 title='A B' path='sub/a b.txt' a-b=x=y"


def test_format_sys_inputs_invalid():
    with pytest.raises(StepUpError, match="`sys_inputs` must be a mapping, got list"):
        format_sys_inputs([("a", 1)])
    with pytest.raises(StepUpError, match="must be a str, int, float or path, got list for 'a'"):
        format_sys_inputs({"a": [1]})
    with pytest.raises(StepUpError, match=r"A value of `sys_inputs` must be .* got bool for 'x'"):
        format_sys_inputs({"x": True})
    with pytest.raises(StepUpError, match="A key of `sys_inputs` cannot contain '='"):
        format_sys_inputs({"a=b": 1})


def test_getenv_split_args(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("STEPUP_REPORT_FOO_ARGS", raising=False)
    assert getenv_split_args("STEPUP_REPORT_FOO_ARGS") == ()
    assert getenv_split_args("STEPUP_REPORT_FOO_ARGS", ["-x"]) == ["-x"]
    monkeypatch.setenv("STEPUP_REPORT_FOO_ARGS", "")
    assert getenv_split_args("STEPUP_REPORT_FOO_ARGS", ["-x"]) == []
    monkeypatch.setenv("STEPUP_REPORT_FOO_ARGS", "-a 'b c'")
    assert getenv_split_args("STEPUP_REPORT_FOO_ARGS", ["-x"]) == ["-a", "b c"]


def test_getenv_split_args_unbalanced_quote(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STEPUP_REPORT_FOO_ARGS", "--title=Toon's")
    with pytest.raises(ConfigError, match="Cannot split STEPUP_REPORT_FOO_ARGS"):
        getenv_split_args("STEPUP_REPORT_FOO_ARGS")


@pytest.mark.parametrize(
    ("module", "name_src", "name"),
    [
        ("compile_tectonic", "doc.tex", "STEPUP_REPORT_TECTONIC_KEEP_DEPS"),
        ("compile_typst", "doc.typ", "STEPUP_REPORT_TYPST_KEEP_DEPS"),
    ],
)
def test_main_env_keep_deps_invalid(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    name_src: str,
    name: str,
):
    """An invalid boolean in a variable is reported with its name before the executable runs."""
    commands = []
    monkeypatch.setattr(
        f"stepup.report.{module}.run_subprocess",
        lambda command, **kwargs: commands.append(command),
    )
    monkeypatch.setenv(name, "maybe")
    (path_tmp / name_src).write_text("", encoding="utf-8")
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(capsys, main.prog, f"^Invalid value of {name}: must be a boolean"):
        main([path_tmp / name_src])
    assert commands == []


@pytest.mark.parametrize(
    ("module", "name_src", "name_out", "name"),
    [
        ("compile_latex", "doc.tex", None, "STEPUP_REPORT_LATEX_ARGS"),
        ("compile_tectonic", "doc.tex", None, "STEPUP_REPORT_TECTONIC_ARGS"),
        ("compile_typst", "doc.typ", None, "STEPUP_REPORT_TYPST_ARGS"),
        ("convert_inkscape", "fig.svg", "fig.pdf", "STEPUP_REPORT_INKSCAPE_ARGS"),
        ("convert_inkscape", "fig.svg", "fig.png", "STEPUP_REPORT_INKSCAPE_ARGS"),
    ],
)
def test_main_env_args_unbalanced_quote(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    name_src: str,
    name_out: str | None,
    name: str,
):
    """An unbalanced quote in a variable is reported before the executable runs."""
    commands = []
    monkeypatch.setattr(
        f"stepup.report.{module}.run_subprocess",
        lambda command, **kwargs: commands.append(command),
    )
    monkeypatch.setenv(name, "--title=Toon's")
    (path_tmp / name_src).write_text("", encoding="utf-8")
    argv = [path_tmp / name_src]
    if name_out is not None:
        argv.append(path_tmp / name_out)
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(capsys, main.prog, f"Cannot split {name}"):
        main(argv)
    assert commands == []
