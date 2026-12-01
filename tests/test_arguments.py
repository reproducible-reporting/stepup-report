# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.arguments and the console scripts that use it."""

import importlib

import pytest
from conftest import raises_reported_error

from stepup.core.exceptions import ConfigError, StepUpError
from stepup.core.path import Path
from stepup.report.arguments import format_sysinp, getenv_split_args, split_args


def test_split_args():
    assert split_args("-a 'b c'\n-d", "foo_args") == ["-a", "b c", "-d"]
    assert split_args(["-a", "b c"], "foo_args") == ["-a", "b c"]
    assert split_args("", "foo_args") == []


def test_split_args_unbalanced_quote():
    with pytest.raises(StepUpError, match="Cannot split `foo_args` like a shell command"):
        split_args("--title=Toon's", "foo_args")


def test_format_sysinp():
    assert format_sysinp(None) == []
    assert format_sysinp({}) == []
    sysinp = {"n": 2, "x": 0.5, "title": "A B", "path": Path("sub/a b.txt"), "a-b": "x=y"}
    assert format_sysinp(sysinp) == [
        "n=2",
        "x=0.5",
        "title='A B'",
        "path='sub/a b.txt'",
        "a-b=x=y",
    ]


def test_format_sysinp_invalid():
    with pytest.raises(StepUpError, match="`sysinp` must be a mapping, got list"):
        format_sysinp([("a", 1)])
    with pytest.raises(StepUpError, match="must be a str, int, float or path, got list for 'a'"):
        format_sysinp({"a": [1]})
    with pytest.raises(StepUpError, match="A key of `sysinp` cannot contain '='"):
        format_sysinp({"a=b": 1})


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
    with raises_reported_error(capsys, main.prog, f"^Invalid value of {name}: not a boolean"):
        main([path_tmp / name_src])
    assert commands == []


@pytest.mark.parametrize(
    ("module", "name_src", "name_out", "name"),
    [
        ("compile_latex", "doc.tex", None, "STEPUP_REPORT_LATEX_ARGS"),
        ("compile_tectonic", "doc.tex", None, "STEPUP_REPORT_TECTONIC_ARGS"),
        ("compile_typst", "doc.typ", None, "STEPUP_REPORT_TYPST_ARGS"),
        ("convert_inkscape", "fig.svg", "fig.pdf", "STEPUP_REPORT_INKSCAPE_PDF_ARGS"),
        ("convert_inkscape", "fig.svg", "fig.png", "STEPUP_REPORT_INKSCAPE_PNG_ARGS"),
        ("convert_weasyprint", "doc.html", None, "STEPUP_REPORT_WEASYPRINT_ARGS"),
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
