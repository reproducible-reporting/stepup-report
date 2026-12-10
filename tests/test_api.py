# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.api."""

import pathlib
import re
import shlex
import types
from typing import Any

import pytest

from stepup.core.exceptions import PathError, StepUpError
from stepup.core.path import Path, StrPath
from stepup.core.pytest import RunCall, parse_command, record_run
from stepup.report.api import (
    add_notes_pdf,
    cat_pdf,
    check_hrefs,
    compile_latex,
    compile_tectonic,
    compile_typst,
    convert_inkscape,
    convert_markdown,
    convert_weasyprint,
    diff_latex,
    flatten_latex,
    nup_pdf,
    rasterize_pdf,
    sanitize_bibtex,
    unplot,
)


@pytest.mark.parametrize("dest", ["other.pdf", "out"])
def test_compile_tectonic_dest_without_slash(dest: str):
    message = f"`dest` must be a directory with a trailing slash, got {dest}."
    with pytest.raises(PathError, match=f"^{re.escape(message)}$"):
        compile_tectonic("paper.tex", dest)


@pytest.fixture
def run_calls(monkeypatch) -> list[RunCall]:
    return record_run(monkeypatch, "stepup.report.api")


@pytest.fixture
def amend_calls(monkeypatch) -> list[dict[str, Any]]:
    """Record the calls of `amend()`, through which `subs_env_vars()` declares variables."""
    calls = []
    monkeypatch.setattr("stepup.core.api.amend", lambda **kwargs: calls.append(kwargs))
    return calls


def test_compile_latex_step_info(run_calls: list[RunCall]):
    compile_latex("paper.tex", path_info="info dir/paper.json")
    (call,) = run_calls
    assert call.command == "sr-compile-latex paper.tex --info='info dir/paper.json'"
    assert call.kwargs["out"] == ["paper.pdf", "paper.aux", "paper.fls", "info dir/paper.json"]
    assert parse_command(call).info == "info dir/paper.json"


def test_compile_latex_workdir(run_calls: list[RunCall]):
    compile_latex("paper.tex", workdir="latex-paper/", path_info="paper.json")
    (call,) = run_calls
    assert call.command == "sr-compile-latex paper.tex --info=paper.json"
    assert call.kwargs["workdir"] == "latex-paper/"
    assert call.kwargs["out"] == ["paper.pdf", "paper.aux", "paper.fls", "paper.json"]


def test_compile_latex_no_make_bbl(run_calls: list[RunCall]):
    compile_latex("paper.tex", make_bbl=False)
    (call,) = run_calls
    assert call.command == "sr-compile-latex paper.tex --no-make-bbl"
    args = parse_command(call)
    assert not args.make_bbl
    assert args.bibtex is None


def test_compile_latex_no_make_bbl_bibtex(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match=r"^`bibtex` only applies when `make_bbl` is `True`\.$"):
        compile_latex("paper.tex", make_bbl=False, bibtex="bibtexu")
    assert run_calls == []


def test_convert_weasyprint_options(run_calls: list[RunCall]):
    convert_weasyprint(
        "doc.html",
        "out/",
        weasyprint_args="--pdf-variant pdf/a-3b",
        path_info="doc.json",
    )
    (call,) = run_calls
    assert call.command == (
        "sr-convert-weasyprint doc.html out/doc.pdf "
        "--weasyprint-args='--pdf-variant pdf/a-3b' --info=doc.json"
    )
    assert call.kwargs["out"] == ["out/doc.pdf", "doc.json"]
    args = parse_command(call)
    assert args.path_out == "out/doc.pdf"
    assert args.weasyprint_args == ["--pdf-variant", "pdf/a-3b"]
    assert args.info == "doc.json"


def test_compile_tectonic_step_info(run_calls: list[RunCall]):
    compile_tectonic("paper.tex", path_info="paper.json")
    (call,) = run_calls
    assert call.command == "sr-compile-tectonic paper.tex --info=paper.json"
    assert call.kwargs["out"] == ["paper.pdf", "paper.json"]
    args = parse_command(call)
    assert args.path_out == "paper.pdf"
    assert args.info == "paper.json"


def test_compile_tectonic_dest(run_calls: list[RunCall]):
    compile_tectonic("paper.tex", "out/", tectonic_args=["-Z", "shell-escape"])
    (call,) = run_calls
    assert call.command == "sr-compile-tectonic paper.tex out/ --tectonic-args='-Z shell-escape'"
    assert call.kwargs["out"] == ["out/paper.pdf"]
    args = parse_command(call)
    assert args.path_out == "out/paper.pdf"
    assert args.tectonic_args == ["-Z", "shell-escape"]


@pytest.mark.parametrize(
    ("func", "path_src"),
    [
        (check_hrefs, "doc.md"),
        (compile_latex, "paper.tex"),
        (compile_tectonic, "paper.tex"),
        (compile_typst, "doc.typ"),
        (convert_inkscape, "fig.svg"),
        (convert_markdown, "doc.md"),
        (convert_weasyprint, "doc.html"),
        (flatten_latex, "paper.tex"),
    ],
)
def test_inp(run_calls: list[RunCall], func, path_src: str):
    func(path_src, inp=["extra.pdf", "sub/table.tex"])
    (call,) = run_calls
    assert call.kwargs["inp"] == [path_src, "extra.pdf", "sub/table.tex"]
    assert "extra.pdf" not in call.command


@pytest.mark.parametrize(
    ("func", "path_src"),
    [
        (check_hrefs, "doc.md"),
        (compile_latex, "paper.tex"),
        (compile_tectonic, "paper.tex"),
        (compile_typst, "doc.typ"),
        (convert_inkscape, "fig.svg"),
        (convert_markdown, "doc.md"),
        (convert_weasyprint, "doc.html"),
        (flatten_latex, "paper.tex"),
    ],
)
def test_inp_single(run_calls: list[RunCall], func, path_src: str):
    func(path_src, inp="fig.pdf")
    (call,) = run_calls
    assert call.kwargs["inp"] == [path_src, "fig.pdf"]


def test_compile_typst_args(run_calls: list[RunCall]):
    compile_typst("doc.typ", "doc.png", typst_args=["--font-path", "my fonts"])
    (call,) = run_calls
    # The arguments are quoted once for the option value and once for the command.
    assert shlex.split(call.command) == [
        "sr-compile-typst",
        "doc.typ",
        "doc.png",
        "--typst-args=--font-path 'my fonts'",
    ]
    assert parse_command(call).typst_args == ["--font-path", "my fonts"]


@pytest.mark.parametrize(
    ("func", "paths", "kwarg", "expected"),
    [
        (compile_latex, ["paper.tex"], "latex_args", "sr-compile-latex paper.tex"),
        (compile_tectonic, ["paper.tex"], "tectonic_args", "sr-compile-tectonic paper.tex"),
        (compile_typst, ["doc.typ"], "typst_args", "sr-compile-typst doc.typ doc.pdf"),
        (convert_inkscape, ["fig.svg"], "inkscape_args", "sr-convert-inkscape fig.svg fig.pdf"),
        (
            convert_weasyprint,
            ["doc.html"],
            "weasyprint_args",
            "sr-convert-weasyprint doc.html doc.pdf",
        ),
        (
            diff_latex,
            ["old.tex", "new.tex", "diff.tex"],
            "latexdiff_args",
            "sr-diff-latex old.tex new.tex diff.tex",
        ),
    ],
)
def test_no_extra_args(run_calls: list[RunCall], func, paths: list[str], kwarg: str, expected: str):
    func(*paths)
    func(*paths, **{kwarg: ()})
    call_default, call_empty = run_calls
    assert call_default.command == expected
    assert call_empty.command == expected
    assert getattr(parse_command(call_default), kwarg) == []
    assert getattr(parse_command(call_empty), kwarg) == []


EXTRA_ARGS_CASES = [
    (compile_latex, ["paper.tex"], "latex_args"),
    (compile_tectonic, ["paper.tex"], "tectonic_args"),
    (compile_typst, ["doc.typ"], "typst_args"),
    (convert_inkscape, ["fig.svg"], "inkscape_args"),
    (convert_weasyprint, ["doc.html"], "weasyprint_args"),
    (diff_latex, ["old.tex", "new.tex", "diff.tex"], "latexdiff_args"),
]


@pytest.mark.parametrize(("func", "paths", "kwarg"), EXTRA_ARGS_CASES)
@pytest.mark.parametrize(
    ("string", "words"),
    [
        ("--first 1 --second", ["--first", "1", "--second"]),
        ("--font-path 'my fonts'", ["--font-path", "my fonts"]),
        ("\n    --first 1\n    --second\n", ["--first", "1", "--second"]),
        ("--first > *.log $HOME", ["--first", ">", "*.log", "$HOME"]),
        ("", []),
    ],
)
def test_extra_args_string(
    run_calls: list[RunCall],
    func,
    paths: list[str],
    kwarg: str,
    string: str,
    words: list[str],
):
    func(*paths, **{kwarg: string})
    func(*paths, **{kwarg: words})
    call_string, call_words = run_calls
    assert call_string.command == call_words.command
    assert getattr(parse_command(call_string), kwarg) == words


@pytest.mark.parametrize(("func", "paths", "kwarg"), EXTRA_ARGS_CASES)
@pytest.mark.parametrize(
    ("value", "got"),
    [
        ({"-a"}, "set"),
        (frozenset(["-a"]), "frozenset"),
        (b"-a", "bytes"),
        (["-a", pathlib.Path("b")], f"an item of type {type(pathlib.Path()).__name__}"),
        (["-a", 1], "an item of type int"),
    ],
)
def test_extra_args_invalid_type(
    run_calls: list[RunCall], func, paths: list[str], kwarg: str, value: object, got: str
):
    message = f"`{kwarg}` must be a string or a sequence of strings, got {got}"
    with pytest.raises(StepUpError, match=f"^{re.escape(message)}"):
        func(*paths, **{kwarg: value})
    assert run_calls == []


@pytest.mark.parametrize(("func", "paths", "kwarg"), EXTRA_ARGS_CASES)
def test_extra_args_unbalanced_quote(run_calls: list[RunCall], func, paths: list[str], kwarg: str):
    with pytest.raises(StepUpError, match=f"Cannot split `{kwarg}`"):
        func(*paths, **{kwarg: "--title=Toon's"})
    assert run_calls == []


@pytest.mark.parametrize(
    "latex_args",
    [
        "-int=batchmode",
        ["--no-file-line-error"],
        "-jobname=x",
        "--output-directory=x",
        "-output-format=dvi",
        "--aux-directory=x",
        "-draftmode",
        "-no-pdf",
        "--no-c-style-errors",
    ],
)
def test_compile_latex_rejected_latex_args(run_calls: list[RunCall], latex_args):
    with pytest.raises(StepUpError, match=r"^`latex_args` must not contain '-"):
        compile_latex("paper.tex", latex_args=latex_args)
    assert run_calls == []


def test_compile_latex_output_comment(run_calls: list[RunCall]):
    compile_latex("paper.tex", latex_args="-output-comment=x")
    assert parse_command(run_calls[0]).latex_args == ["-output-comment=x"]


def test_compile_typst_step_info(run_calls: list[RunCall]):
    compile_typst("doc.typ", path_info="doc.json")
    (call,) = run_calls
    assert call.command == "sr-compile-typst doc.typ doc.pdf --info=doc.json"
    assert call.kwargs["out"] == ["doc.pdf", "doc.json"]
    assert parse_command(call).info == "doc.json"


def test_compile_typst_options(run_calls: list[RunCall]):
    compile_typst(
        "doc.typ",
        "doc.png",
        path_root="..",
        sys_inputs={"title": "A B", "n": 2},
        sys_input_paths={"data": "data.json"},
        resolution=300,
        typst="my-typst",
        typst_args=["--pages", "2"],
        path_info="doc.json",
    )
    (call,) = run_calls
    assert call.command == (
        "sr-compile-typst doc.typ doc.png --root=.. --sys-input title='A B' n=2 "
        "--sys-input-path data=data.json --resolution=300 "
        "--typst=my-typst --typst-args='--pages 2' --info=doc.json"
    )
    assert call.kwargs["inp"] == ["doc.typ", "data.json"]
    assert call.kwargs["out"] == ["doc.png", "doc.json"]
    args = parse_command(call)
    assert args.path_out == "doc.png"
    assert args.root == ".."
    assert args.sys_inputs == ["title=A B", "n=2"]
    assert args.sys_input_paths == {"data": "data.json"}
    assert args.resolution == 300
    assert args.typst == "my-typst"
    assert args.typst_args == ["--pages", "2"]
    assert args.info == "doc.json"


@pytest.mark.parametrize(
    ("path_root", "workdir", "root", "env"),
    [
        ("..", ".", "..", []),
        ("lib/../", ".", "./", []),
        ("my root/", ".", "my root/", []),
        ("${PROJECT}", ".", "proj/", [{"env": {"PROJECT"}}]),
        ("${ROOT}", "sub", "..", []),
    ],
)
def test_compile_typst_path_root(
    run_calls: list[RunCall],
    amend_calls: list[dict[str, Any]],
    monkeypatch,
    path_root: str,
    workdir: str,
    root: str,
    env: list[dict[str, Any]],
):
    """The root is substituted and normalized as the other paths, relative to `workdir`."""
    monkeypatch.setenv("PROJECT", "proj/")
    compile_typst("doc.typ", path_root=path_root, workdir=workdir)
    (call,) = run_calls
    assert call.command == f"sr-compile-typst doc.typ doc.pdf --root={shlex.quote(root)}"
    assert call.kwargs["workdir"] == workdir
    assert amend_calls == env
    assert parse_command(call).root == root


@pytest.mark.parametrize(
    ("sys_input_paths", "workdir", "words", "paths"),
    [
        ({"data": "my data.json"}, ".", "data='my data.json'", ["my data.json"]),
        (
            {"a-b": "x/../fig.svg", "two words": "/abs/x.csv"},
            ".",
            "a-b=fig.svg 'two words'=/abs/x.csv",
            ["fig.svg", "/abs/x.csv"],
        ),
        ({"data": "${ROOT}/data.json"}, "sub", "data=../data.json", ["../data.json"]),
    ],
)
def test_compile_typst_sys_input_paths(
    run_calls: list[RunCall],
    sys_input_paths: dict[str, str],
    workdir: str,
    words: str,
    paths: list[str],
):
    """The paths are substituted and normalized as the other paths, and are inputs of the step."""
    compile_typst("doc.typ", workdir=workdir, sys_input_paths=sys_input_paths)
    (call,) = run_calls
    assert call.command == f"sr-compile-typst doc.typ doc.pdf --sys-input-path {words}"
    assert call.kwargs["inp"] == ["doc.typ", *paths]
    assert parse_command(call).sys_input_paths == dict(zip(sys_input_paths, paths, strict=True))


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        (
            {"sys_input_paths": [("a", "x")]},
            "`sys_input_paths` must be a mapping, got list.",
        ),
        (
            {"sys_input_paths": {"a": 1}},
            "A value of `sys_input_paths` must be a path, got int for 'a'.",
        ),
        (
            {"sys_input_paths": {"-a": "x"}},
            "A key of `sys_input_paths` cannot start with '-', got '-a'.",
        ),
        (
            {"sys_input_paths": {"a": "x "}},
            "A value of `sys_input_paths` cannot start or end with whitespace, got 'x ' for 'a'.",
        ),
        (
            {"sys_inputs": {"a": 1}, "sys_input_paths": {"a": "x"}},
            "The key 'a' appears in both `sys_inputs` and `sys_input_paths`.",
        ),
        (
            {"sys_input_paths": {"a": "data/"}},
            "`sys_input_paths` must not contain a directory, got data/ for 'a'.",
        ),
    ],
)
def test_compile_typst_sys_input_paths_invalid(
    run_calls: list[RunCall], kwargs: dict[str, Any], message: str
):
    with pytest.raises(StepUpError, match=f"^{re.escape(message)}$"):
        compile_typst("doc.typ", **kwargs)
    assert run_calls == []


def test_compile_typst_sys_input_paths_existing_dir(
    run_calls: list[RunCall], monkeypatch, path_tmp: Path
):
    """A path that is a directory is rejected also without a trailing slash."""
    monkeypatch.chdir(path_tmp)
    Path("sub/data").makedirs_p()
    message = "`sys_input_paths` must not contain a directory, got data for 'a'."
    with pytest.raises(PathError, match=f"^{re.escape(message)}$"):
        compile_typst("doc.typ", workdir="sub", sys_input_paths={"a": "data"})
    assert run_calls == []


TYPST_REASON_ROOT = "the project root is set with `path_root`"
TYPST_REASON_RESOLUTION = "the resolution is set with `resolution`"
TYPST_REASON_FORMAT = "the output format follows from the extension of `dest`"
TYPST_REASON_DEPS = "sr-compile-typst writes the dependency file to detect the inputs"


@pytest.mark.parametrize(
    ("typst_args", "word", "reason"),
    [
        ("--root ..", "--root", TYPST_REASON_ROOT),
        ("--root=..", "--root=..", TYPST_REASON_ROOT),
        (["--pages", "2", "--root", "my root"], "--root", TYPST_REASON_ROOT),
        ("-- --root ..", "--root", TYPST_REASON_ROOT),
        ("--ppi 300", "--ppi", TYPST_REASON_RESOLUTION),
        ("--ppi=300", "--ppi=300", TYPST_REASON_RESOLUTION),
        ("--format svg", "--format", TYPST_REASON_FORMAT),
        ("--format=svg", "--format=svg", TYPST_REASON_FORMAT),
        ("-f svg", "-f", TYPST_REASON_FORMAT),
        ("-fsvg", "-fsvg", TYPST_REASON_FORMAT),
        ("-f=svg", "-f=svg", TYPST_REASON_FORMAT),
        ("--deps x.json", "--deps", TYPST_REASON_DEPS),
        ("--deps=x.json", "--deps=x.json", TYPST_REASON_DEPS),
        ("--deps-format make", "--deps-format", TYPST_REASON_DEPS),
        ("--deps-format=make", "--deps-format=make", TYPST_REASON_DEPS),
    ],
)
def test_compile_typst_rejected_typst_args(
    run_calls: list[RunCall], typst_args: str | list[str], word: str, reason: str
):
    message = f"`typst_args` must not contain {word!r}, because {reason}."
    with pytest.raises(StepUpError, match=f"^{re.escape(message)}$"):
        compile_typst("doc.typ", "doc.png", typst_args=typst_args)
    assert run_calls == []


@pytest.mark.parametrize(
    "typst_args",
    [
        "--pages 2 --no-pdf-tags",
        "--input root=.. --input ppi=300 --input format=svg",
        "--package-path deps --font-path fonts",
        "--pdf-standard a-2b",
        "-j 2",
    ],
)
def test_compile_typst_accepted_typst_args(run_calls: list[RunCall], typst_args: str):
    """Only the options that `sr-compile-typst` sets are rejected, not their names as values."""
    compile_typst("doc.typ", typst_args=typst_args)
    assert parse_command(run_calls[0]).typst_args == shlex.split(typst_args)


@pytest.mark.parametrize("dest", ["doc.pdf", "doc.svg", "doc.html", "doc-{p}.SVG"])
def test_compile_typst_resolution_not_png(run_calls: list[RunCall], dest: str):
    with pytest.raises(StepUpError, match=r"^`resolution` only applies to PNG output, got "):
        compile_typst("doc.typ", dest, resolution=300)
    assert run_calls == []


def test_compile_typst_resolution_png_any_case(run_calls: list[RunCall]):
    compile_typst("doc.typ", "doc.PNG", resolution=300)
    (call,) = run_calls
    assert call.command == "sr-compile-typst doc.typ doc.PNG --resolution=300"
    assert parse_command(call).resolution == 300


def test_compile_typst_resolution_invalid_not_png(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match="`resolution` must be a strictly positive integer"):
        compile_typst("doc.typ", resolution=0)
    assert run_calls == []


def test_compile_typst_sys_inputs_mapping(run_calls: list[RunCall]):
    compile_typst("doc.typ", sys_inputs=types.MappingProxyType({"n": 2}))
    (call,) = run_calls
    assert call.command == "sr-compile-typst doc.typ doc.pdf --sys-input n=2"
    assert parse_command(call).sys_inputs == ["n=2"]


def test_compile_typst_sys_inputs_key(run_calls: list[RunCall]):
    """A key need not be an identifier, because Typst reads it with `sys.inputs.at()`."""
    compile_typst("doc.typ", sys_inputs={"a-b": 1, "two words": "x=y"})
    (call,) = run_calls
    assert call.command == "sr-compile-typst doc.typ doc.pdf --sys-input a-b=1 'two words'=x=y"
    assert parse_command(call).sys_inputs == ["a-b=1", "two words=x=y"]


def test_compile_typst_sys_inputs_bool(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match=r"^A value of `sys_inputs` must be .* got bool for 'x'"):
        compile_typst("doc.typ", sys_inputs={"x": True})
    assert run_calls == []


def test_compile_tectonic_options(run_calls: list[RunCall]):
    compile_tectonic(
        "paper.tex",
        "out/",
        tectonic="my-tectonic",
        tectonic_args=["-Z", "shell-escape"],
        path_info="paper.json",
    )
    (call,) = run_calls
    assert call.command == (
        "sr-compile-tectonic paper.tex out/ --tectonic=my-tectonic "
        "--tectonic-args='-Z shell-escape' --info=paper.json"
    )
    args = parse_command(call)
    assert args.path_out == "out/paper.pdf"
    assert args.tectonic == "my-tectonic"
    assert args.tectonic_args == ["-Z", "shell-escape"]
    assert args.info == "paper.json"


@pytest.mark.parametrize(
    ("dest", "path_out"),
    [
        (None, "paper.pdf"),
        ("paper.pdf", "paper.pdf"),
        ("out/", "out/paper.pdf"),
        ("paper.svg", "paper.svg"),
        ("paper.png", "paper.png"),
        ("paper.PDF", "paper.PDF"),
        ("paper.html", "paper.html"),
    ],
)
def test_compile_typst_out(run_calls: list[RunCall], dest: str | None, path_out: str):
    compile_typst("paper.typ", dest)
    (call,) = run_calls
    assert call.command == f"sr-compile-typst paper.typ {path_out}"
    assert call.kwargs["out"] == [path_out]
    assert parse_command(call).path_out == path_out


def test_compile_latex_without_step_info(run_calls: list[RunCall]):
    compile_latex("paper.tex")
    (call,) = run_calls
    assert call.command == "sr-compile-latex paper.tex"
    assert call.kwargs["out"] == ["paper.pdf", "paper.aux", "paper.fls"]
    args = parse_command(call)
    assert args.tex == "paper.tex"
    assert args.make_bbl
    assert args.max_runs == 5
    assert args.info is None


def test_compile_latex_max_runs_explicit_default(run_calls: list[RunCall]):
    # An explicit value overrides the variable, also when it equals the built-in default.
    compile_latex("paper.tex", max_runs=5)
    (call,) = run_calls
    assert call.command == "sr-compile-latex paper.tex --max-runs=5"
    assert parse_command(call).max_runs == 5


def test_compile_latex_max_runs_minimum(run_calls: list[RunCall]):
    compile_latex("paper.tex", max_runs=2)
    (call,) = run_calls
    assert parse_command(call).max_runs == 2


@pytest.mark.parametrize("value", [1, 0, -5, 2.0, True, "5"])
def test_compile_latex_max_runs_invalid(run_calls: list[RunCall], value: object):
    message = f"`max_runs` must be an integer of at least 2, got {re.escape(repr(value))}\\."
    with pytest.raises(StepUpError, match=message):
        compile_latex("paper.tex", max_runs=value)
    assert run_calls == []


def test_compile_latex_options(run_calls: list[RunCall]):
    compile_latex(
        "paper.tex",
        max_runs=3,
        latex="lualatex",
        bibtex="biber",
        latex_args=["-shell-escape", "-synctex=1"],
        path_info="paper.json",
    )
    (call,) = run_calls
    assert call.command == (
        "sr-compile-latex paper.tex --max-runs=3 --latex=lualatex --bibtex=biber "
        "--latex-args='-shell-escape -synctex=1' --info=paper.json"
    )
    args = parse_command(call)
    assert args.max_runs == 3
    assert args.latex == "lualatex"
    assert args.bibtex == "biber"
    assert args.latex_args == ["-shell-escape", "-synctex=1"]
    assert args.info == "paper.json"


def test_diff_latex_default_args(run_calls: list[RunCall]):
    diff_latex("old.tex", "new.tex", "diff.tex")
    (call,) = run_calls
    assert call.command == "sr-diff-latex old.tex new.tex diff.tex"
    assert call.kwargs["inp"] == ["old.tex", "new.tex"]
    assert call.kwargs["out"] == "diff.tex"
    assert "shell" not in call.kwargs
    args = parse_command(call)
    assert [args.old, args.new] == call.kwargs["inp"]
    assert args.path_out == "diff.tex"
    assert args.latexdiff_args == []


def test_diff_latex_options(run_calls: list[RunCall]):
    diff_latex(
        "old.tex",
        "new.tex",
        "diff.tex",
        latexdiff="my latexdiff",
        latexdiff_args="--type=CFONT '--exclude-textcmd=a b'",
    )
    (call,) = run_calls
    assert shlex.split(call.command) == [
        "sr-diff-latex",
        "old.tex",
        "new.tex",
        "diff.tex",
        "--latexdiff=my latexdiff",
        "--latexdiff-args=--type=CFONT '--exclude-textcmd=a b'",
    ]
    args = parse_command(call)
    assert args.latexdiff == "my latexdiff"
    assert args.latexdiff_args == ["--type=CFONT", "--exclude-textcmd=a b"]


def test_diff_latex_inp(run_calls: list[RunCall]):
    diff_latex(
        "old/paper.tex",
        "new/paper.tex",
        "diff.tex",
        inp=["old/intro.tex", "new/intro.tex"],
        latexdiff_args="--flatten",
    )
    (call,) = run_calls
    assert call.kwargs["inp"] == [
        "old/paper.tex",
        "new/paper.tex",
        "old/intro.tex",
        "new/intro.tex",
    ]
    assert "intro" not in call.command


def test_diff_latex_dest_dir(run_calls: list[RunCall]):
    diff_latex("old/paper.tex", "new/paper.tex", "diff/")
    (call,) = run_calls
    assert call.command == "sr-diff-latex old/paper.tex new/paper.tex diff/paper.tex"
    assert call.kwargs["out"] == "diff/paper.tex"
    assert parse_command(call).path_out == "diff/paper.tex"


def test_diff_latex_dest_extension():
    with pytest.raises(PathError, match="extension"):
        diff_latex("old.bbl", "new.bbl", "diff.tex")


@pytest.mark.parametrize("dest", ["v1/", "v1/Paper.TEX"])
def test_diff_latex_dest_is_old(dest: str):
    with pytest.raises(PathError, match=r"^`dest` must give an output path other than the input"):
        diff_latex("v1/paper.tex", "v2/paper.tex", dest)


@pytest.mark.parametrize("dest", ["notes.pdf", "./NOTES.pdf"])
def test_add_notes_pdf_dest_is_notes(dest: str):
    with pytest.raises(PathError, match=r"^`dest` must give an output path other than the input"):
        add_notes_pdf("slides.pdf", "notes.pdf", dest)


def test_add_notes_pdf_dest_dir(run_calls: list[RunCall]):
    add_notes_pdf("doc.pdf", "notes.pdf", "out/")
    (call,) = run_calls
    assert call.command == "sr-add-notes-pdf doc.pdf notes.pdf out/doc.pdf"
    assert call.kwargs["out"] == "out/doc.pdf"
    args = parse_command(call)
    assert [args.pdf, args.notes] == call.kwargs["inp"]
    assert args.path_out == "out/doc.pdf"


def test_cat_pdf_dest_dir():
    with pytest.raises(PathError, match=r"\.pdf"):
        cat_pdf(["a.pdf", "b.pdf"], "out/")


@pytest.mark.parametrize("dest", ["a.pdf", "./A.PDF", "sub/../b.pdf"])
def test_cat_pdf_dest_is_input(dest: str):
    with pytest.raises(PathError, match=r"^`dest` must give an output path other than the input"):
        cat_pdf(["a.pdf", "b.pdf"], dest)


def test_check_hrefs_config(run_calls: list[RunCall]):
    check_hrefs("doc.md", path_config="hrefs.yaml")
    (call,) = run_calls
    assert call.command == "sr-check-hrefs doc.md --config=hrefs.yaml"
    assert call.kwargs["inp"] == ["doc.md", "hrefs.yaml"]
    args = parse_command(call)
    assert [args.src, args.config] == call.kwargs["inp"]


def test_convert_inkscape_default(run_calls: list[RunCall]):
    convert_inkscape("fig.svg")
    (call,) = run_calls
    assert call.command == "sr-convert-inkscape fig.svg fig.pdf"
    assert call.kwargs["out"] == ["fig.pdf"]
    args = parse_command(call)
    assert args.svg == "fig.svg"
    assert args.path_out == "fig.pdf"
    assert args.inkscape_args == []
    assert args.info is None


def test_convert_inkscape_png(run_calls: list[RunCall]):
    convert_inkscape("fig.svg", "out/fig.png", inkscape_args=["-T"], path_info="fig.json")
    (call,) = run_calls
    assert (
        call.command == "sr-convert-inkscape fig.svg out/fig.png --inkscape-args=-T --info=fig.json"
    )
    assert call.kwargs["out"] == ["out/fig.png", "fig.json"]
    args = parse_command(call)
    assert args.path_out == "out/fig.png"
    assert args.inkscape_args == ["-T"]
    assert args.resolution is None
    assert args.info == "fig.json"


@pytest.mark.parametrize("dest", ["fig.png", "fig.pdf"])
def test_convert_inkscape_resolution(run_calls: list[RunCall], dest: str):
    """The resolution applies to PNG output and to rasterized filters in PDF output."""
    convert_inkscape("fig.svg", dest, resolution=300)
    (call,) = run_calls
    assert call.command == f"sr-convert-inkscape fig.svg {dest} --resolution=300"
    assert parse_command(call).resolution == 300


@pytest.mark.parametrize(
    "inkscape_args",
    [
        "--export-dpi=300",
        ["--export-dpi", "300"],
        "-d 300",
        "-Td 300",
        "-dT 300",
        "-T --export-dpi=300",
    ],
)
def test_convert_inkscape_rejected_inkscape_args(run_calls: list[RunCall], inkscape_args):
    with pytest.raises(StepUpError, match=r"^`inkscape_args` must not contain '-.*`resolution`"):
        convert_inkscape("fig.svg", "fig.png", inkscape_args=inkscape_args)
    assert run_calls == []


@pytest.mark.parametrize(
    "inkscape_args",
    [
        "-T",
        "--export-dpi-x=300",
        "--export-id=d --export-id-only",
        "-w 300",
        "-- -d",
    ],
)
def test_convert_inkscape_accepted_inkscape_args(run_calls: list[RunCall], inkscape_args: str):
    """Only the spellings of `--export-dpi` that Inkscape accepts are rejected."""
    convert_inkscape("fig.svg", "fig.png", inkscape_args=inkscape_args)
    assert parse_command(run_calls[0]).inkscape_args == shlex.split(inkscape_args)


def test_convert_inkscape_wrong_extension():
    with pytest.raises(PathError):
        convert_inkscape("fig.svg", "fig.jpg")


@pytest.mark.parametrize(
    ("paths_css", "expected"),
    [
        ("page.css", ["page.css"]),
        (pathlib.Path("page.css"), ["page.css"]),
        (["a.css", pathlib.Path("b c.css")], ["a.css", "b c.css"]),
    ],
)
def test_convert_markdown_css(
    run_calls: list[RunCall], paths_css: StrPath | list[StrPath], expected: list[str]
):
    convert_markdown("doc.md", paths_css=paths_css)
    (call,) = run_calls
    assert call.kwargs["inp"] == ["doc.md", *expected]
    args = parse_command(call)
    assert [args.markdown, *args.css] == call.kwargs["inp"]
    assert args.css == expected


def test_convert_markdown_default_css(run_calls: list[RunCall]):
    convert_markdown("doc.md")
    (call,) = run_calls
    assert call.command == "sr-convert-markdown doc.md doc.html"
    assert call.kwargs["inp"] == ["doc.md"]
    assert parse_command(call).css == []


@pytest.mark.parametrize("paths", [{"a.pdf", "b.pdf"}, frozenset(["a.pdf", "b.pdf"])])
def test_cat_pdf_set(run_calls: list[RunCall], paths: set[str]):
    with pytest.raises(StepUpError, match=r"^`paths_pdf` must be ordered, got a "):
        cat_pdf(paths, "out.pdf")
    assert run_calls == []


def test_convert_markdown_css_set(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match=r"^`paths_css` must be ordered, got a set"):
        convert_markdown("doc.md", paths_css={"a.css", "b.css"})
    assert run_calls == []


@pytest.mark.parametrize(
    "paths_css", ["https://example.com/a.css", ["a.css", "http://example.com/b.css"]]
)
def test_convert_markdown_css_url(run_calls: list[RunCall], paths_css: str | list[str]):
    with pytest.raises(PathError, match=r"^`paths_css` must contain local files, not URLs, got "):
        convert_markdown("doc.md", paths_css=paths_css)
    assert run_calls == []


def test_convert_markdown_step_info(run_calls: list[RunCall]):
    convert_markdown("doc.md", paths_css="page.css", path_info="doc.json")
    (call,) = run_calls
    assert call.command == "sr-convert-markdown doc.md doc.html --css page.css --info=doc.json"
    assert call.kwargs["out"] == ["doc.html", "doc.json"]
    args = parse_command(call)
    assert args.css == ["page.css"]
    assert args.info == "doc.json"


def test_convert_weasyprint_step_info(run_calls: list[RunCall]):
    convert_weasyprint("doc.html", path_info="doc.json")
    (call,) = run_calls
    assert call.command == "sr-convert-weasyprint doc.html doc.pdf --info=doc.json"
    assert call.kwargs["out"] == ["doc.pdf", "doc.json"]
    assert parse_command(call).info == "doc.json"


@pytest.mark.parametrize(
    ("dest", "path_flat"),
    [(None, "sub/paper-flat.tex"), ("flat/", "flat/paper.tex"), ("flat.tex", "flat.tex")],
)
def test_flatten_latex_dest(run_calls: list[RunCall], dest: str | None, path_flat: str):
    flatten_latex("sub/paper.tex", dest)
    (call,) = run_calls
    assert call.command == f"sr-flatten-latex sub/paper.tex {path_flat}"
    assert call.kwargs["out"] == [path_flat]
    args = parse_command(call)
    assert args.path_out == path_flat
    assert args.info is None


def test_flatten_latex_step_info(run_calls: list[RunCall]):
    flatten_latex("paper.tex", path_info="paper.json")
    (call,) = run_calls
    assert call.command == "sr-flatten-latex paper.tex paper-flat.tex --info=paper.json"
    assert call.kwargs["out"] == ["paper-flat.tex", "paper.json"]
    assert parse_command(call).info == "paper.json"


def test_nup_pdf_dest_dir(run_calls: list[RunCall]):
    nup_pdf("doc.pdf", "nup/")
    (call,) = run_calls
    assert call.command == "sr-nup-pdf doc.pdf nup/doc.pdf"
    assert call.kwargs["out"] == "nup/doc.pdf"
    args = parse_command(call)
    assert args.path_out == "nup/doc.pdf"
    assert [args.nrow, args.ncol, args.margin, args.page_format] == [2, 2, 10.0, "A4-L"]


def test_nup_pdf_dest_keyword(run_calls: list[RunCall]):
    nup_pdf("doc.pdf", dest="nup/")
    (call,) = run_calls
    assert call.command == "sr-nup-pdf doc.pdf nup/doc.pdf"


def test_nup_pdf_input_keyword(run_calls: list[RunCall]):
    with pytest.raises(TypeError, match="positional-only"):
        nup_pdf(path_pdf="doc.pdf", dest="nup/")
    assert run_calls == []


def test_nup_pdf_options(run_calls: list[RunCall]):
    nup_pdf("doc.pdf", "nup.pdf", nrow=1, ncol=3, margin=5.0, page_format="A3-L")
    (call,) = run_calls
    assert call.command == (
        "sr-nup-pdf doc.pdf nup.pdf --nrow=1 --ncol=3 --margin=5.0 --page-format=A3-L"
    )
    args = parse_command(call)
    assert [args.nrow, args.ncol, args.margin, args.page_format] == [1, 3, 5.0, "A3-L"]


def test_rasterize_pdf_options(run_calls: list[RunCall]):
    rasterize_pdf("doc.pdf", "out/", resolution=150, quality=80)
    (call,) = run_calls
    assert call.command == "sr-rasterize-pdf doc.pdf out/doc.pdf --resolution=150 --quality=80"
    args = parse_command(call)
    assert args.path_out == "out/doc.pdf"
    assert args.resolution == 150
    assert args.quality == 80


def test_rasterize_pdf_png(run_calls: list[RunCall]):
    rasterize_pdf("doc.pdf", "doc.png")
    (call,) = run_calls
    assert call.command == "sr-rasterize-pdf doc.pdf doc.png"
    assert call.kwargs["out"] == ["doc.png"]
    assert parse_command(call).path_out == "doc.png"


def test_rasterize_pdf_png_placeholders(run_calls: list[RunCall]):
    rasterize_pdf("doc.pdf", "doc-{p}.png", resolution=50)
    (call,) = run_calls
    assert call.command == "sr-rasterize-pdf doc.pdf 'doc-{p}.png' --resolution=50"
    assert call.kwargs["out"] == []
    args = parse_command(call)
    assert args.path_out == "doc-{p}.png"
    assert args.resolution == 50
    assert args.info is None


@pytest.mark.parametrize(
    ("dest", "paths_out"),
    [("out/", ["out/doc.pdf", "doc.json"]), ("doc-{p}.png", ["doc.json"])],
)
def test_rasterize_pdf_step_info(run_calls: list[RunCall], dest: str, paths_out: list[str]):
    rasterize_pdf("doc.pdf", dest, resolution=80, path_info="doc.json")
    (call,) = run_calls
    assert call.command.endswith(" --info=doc.json")
    assert call.kwargs["out"] == paths_out
    assert parse_command(call).info == "doc.json"


@pytest.mark.parametrize("value", [0, -5, 2.0, True])
@pytest.mark.parametrize(
    ("func", "args", "name"),
    [
        pytest.param(compile_typst, ("doc.typ", "doc.png"), "resolution", id="typst-resolution"),
        pytest.param(
            convert_inkscape, ("fig.svg", "fig.png"), "resolution", id="inkscape-resolution"
        ),
        pytest.param(nup_pdf, ("doc.pdf", "nup.pdf"), "nrow", id="nup-nrow"),
        pytest.param(nup_pdf, ("doc.pdf", "nup.pdf"), "ncol", id="nup-ncol"),
        pytest.param(rasterize_pdf, ("doc.pdf", "out/"), "resolution", id="rasterize-resolution"),
        pytest.param(rasterize_pdf, ("doc.pdf", "out/"), "quality", id="rasterize-quality"),
    ],
)
def test_not_positive(run_calls: list[RunCall], func, args: tuple, name: str, value: object):
    with pytest.raises(StepUpError, match=f"`{name}` must be a strictly positive integer"):
        func(*args, **{name: value})
    assert run_calls == []


@pytest.mark.parametrize("value", [-1.0, float("nan"), float("inf"), True, "5"])
def test_nup_pdf_margin_invalid(run_calls: list[RunCall], value: object):
    with pytest.raises(StepUpError, match="`margin` must be a finite non-negative number"):
        nup_pdf("doc.pdf", "nup.pdf", margin=value)
    assert run_calls == []


@pytest.mark.parametrize("value", [4, True, pathlib.Path("A4")])
def test_nup_pdf_page_format_invalid(run_calls: list[RunCall], value: object):
    with pytest.raises(StepUpError, match=r"^`page_format` must be a string, got "):
        nup_pdf("doc.pdf", "nup.pdf", page_format=value)
    assert run_calls == []


def test_nup_pdf_margin_zero(run_calls: list[RunCall]):
    nup_pdf("doc.pdf", "nup.pdf", margin=0.0)
    (call,) = run_calls
    assert call.command == "sr-nup-pdf doc.pdf nup.pdf --margin=0.0"
    assert parse_command(call).margin == 0.0


@pytest.mark.parametrize("dest", ["doc.png", "doc.PNG", "doc-{p}.png"])
def test_rasterize_pdf_png_quality(run_calls: list[RunCall], dest: str):
    with pytest.raises(StepUpError, match=rf"^`quality` only applies to PDF output, got {dest}\.$"):
        rasterize_pdf("doc.pdf", dest, quality=80)
    assert run_calls == []


def test_rasterize_pdf_quality_pdf_any_case(run_calls: list[RunCall]):
    rasterize_pdf("doc.pdf", "out.PDF", quality=80)
    (call,) = run_calls
    assert parse_command(call).quality == 80


def test_rasterize_pdf_png_quality_invalid(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match="`quality` must be a strictly positive integer"):
        rasterize_pdf("doc.pdf", "doc.png", quality=0)
    assert run_calls == []


def test_rasterize_pdf_quality_max(run_calls: list[RunCall]):
    rasterize_pdf("doc.pdf", "out.pdf", quality=100)
    (call,) = run_calls
    assert parse_command(call).quality == 100


@pytest.mark.parametrize("dest", ["out.pdf", "out.png"])
def test_rasterize_pdf_quality_too_large(run_calls: list[RunCall], dest: str):
    with pytest.raises(StepUpError, match=r"`quality` must be at most 100, got 101\."):
        rasterize_pdf("doc.pdf", dest, quality=101)
    assert run_calls == []


@pytest.mark.parametrize(
    ("func", "args"),
    [
        pytest.param(add_notes_pdf, ("Doc.PDF", "Notes.PDF", "out/"), id="add_notes_pdf"),
        pytest.param(cat_pdf, (["A.PDF", "b.pdf"], "Out.Pdf"), id="cat_pdf"),
        pytest.param(compile_latex, ("Paper.TEX",), id="compile_latex"),
        pytest.param(compile_tectonic, ("Paper.TEX",), id="compile_tectonic"),
        pytest.param(compile_typst, ("Doc.TYP", "Doc.PNG"), id="compile_typst"),
        pytest.param(convert_inkscape, ("Fig.SVG", "Fig.PNG"), id="convert_inkscape"),
        pytest.param(convert_markdown, ("Doc.MD",), id="convert_markdown"),
        pytest.param(convert_weasyprint, ("Doc.HTML",), id="convert_weasyprint"),
        pytest.param(diff_latex, ("old/Paper.TEX", "new/Paper.TEX", "Diff.tex"), id="diff_latex"),
        pytest.param(flatten_latex, ("Paper.TEX",), id="flatten_latex"),
        pytest.param(rasterize_pdf, ("Doc.PDF", "Doc.PNG"), id="rasterize_pdf"),
        pytest.param(sanitize_bibtex, ("Refs.BIB", "out/"), id="sanitize_bibtex"),
    ],
)
def test_suffix_any_case(run_calls: list[RunCall], func, args: tuple):
    """The extensions of the paths are recognized in any case, also by the console scripts."""
    func(*args)
    (call,) = run_calls
    parse_command(call)


@pytest.mark.parametrize(
    ("func", "args", "kwargs"),
    [
        pytest.param(add_notes_pdf, ("doc.txt", "notes.pdf", "out/"), {}, id="add_notes_pdf"),
        pytest.param(add_notes_pdf, ("doc.pdf", "notes.txt", "out/"), {}, id="add_notes_pdf_notes"),
        pytest.param(add_notes_pdf, ("doc.pdf", "notes.pdf", "out.txt"), {}, id="add_notes_dest"),
        pytest.param(add_notes_pdf, ("doc.pdf", "notes.pdf", "./"), {}, id="add_notes_same"),
        pytest.param(cat_pdf, (["a.pdf", "b.txt"], "out.pdf"), {}, id="cat_pdf"),
        pytest.param(cat_pdf, ("a.pdf", "out.txt"), {}, id="cat_pdf_dest"),
        pytest.param(check_hrefs, ("doc.txt",), {}, id="check_hrefs"),
        pytest.param(compile_latex, ("paper.typ",), {}, id="compile_latex"),
        pytest.param(compile_tectonic, ("paper.typ",), {}, id="compile_tectonic"),
        pytest.param(compile_typst, ("paper.tex",), {}, id="compile_typst"),
        pytest.param(compile_typst, ("doc.typ", "doc-{p}.pdf"), {}, id="typst_pdf_placeholder"),
        pytest.param(compile_typst, ("doc.typ", "doc-{t}.html"), {}, id="typst_html_placeholder"),
        pytest.param(compile_typst, ("doc.typ", "out{p}/x.svg"), {}, id="typst_placeholder_dir"),
        pytest.param(compile_typst, ("paper.typ", "paper.jpg"), {}, id="compile_typst_dest"),
        pytest.param(convert_inkscape, ("fig.pdf",), {}, id="convert_inkscape"),
        pytest.param(convert_markdown, ("doc.txt",), {}, id="convert_markdown"),
        pytest.param(convert_markdown, ("doc.md", "doc.htm"), {}, id="convert_markdown_dest"),
        pytest.param(convert_weasyprint, ("doc.htm",), {}, id="convert_weasyprint"),
        pytest.param(convert_weasyprint, ("doc.html", "doc.ps"), {}, id="convert_weasyprint_dest"),
        pytest.param(diff_latex, ("old.txt", "new.tex", "diff.tex"), {}, id="diff_latex_old"),
        pytest.param(diff_latex, ("old.txt", "new.txt", "diff.txt"), {}, id="diff_latex_new"),
        pytest.param(diff_latex, ("old.bbl", "new.tex", "diff.tex"), {}, id="diff_latex_mixed"),
        pytest.param(diff_latex, ("old.tex", "new.tex", "./"), {}, id="diff_latex_same"),
        pytest.param(flatten_latex, ("paper.txt",), {}, id="flatten_latex"),
        pytest.param(flatten_latex, ("paper.tex", "flat.txt"), {}, id="flatten_latex_dest"),
        pytest.param(nup_pdf, ("doc.txt", "out/"), {}, id="nup_pdf"),
        pytest.param(nup_pdf, ("doc.pdf", "out.png"), {}, id="nup_pdf_dest"),
        pytest.param(rasterize_pdf, ("doc.txt", "out/"), {}, id="rasterize_pdf"),
        pytest.param(rasterize_pdf, ("doc.pdf", "doc.jpg"), {}, id="rasterize_pdf_dest"),
        pytest.param(rasterize_pdf, ("doc.pdf", "doc-{p}.pdf"), {}, id="rasterize_pdf_placeholder"),
        pytest.param(
            rasterize_pdf, ("doc.pdf", "doc-{t}.PDF"), {}, id="rasterize_pdf_placeholder_t"
        ),
        pytest.param(
            rasterize_pdf, ("doc.pdf", "out{p}/x.png"), {}, id="rasterize_placeholder_dir"
        ),
        pytest.param(sanitize_bibtex, ("refs.txt",), {}, id="sanitize_bibtex"),
        pytest.param(
            sanitize_bibtex, ("refs.bib",), {"paths_cites": "paper.log"}, id="bibtex_cites"
        ),
        pytest.param(
            sanitize_bibtex,
            ("refs.bib",),
            {"paths_cites": ["paper.aux", "si.log"]},
            id="bibtex_cites_list",
        ),
        pytest.param(sanitize_bibtex, ("refs.bib", "refs.bib"), {}, id="sanitize_bibtex_same"),
        pytest.param(unplot, ("fig.png",), {}, id="unplot"),
        pytest.param(unplot, ("fig.svg", "fig.csv"), {}, id="unplot_dest"),
        pytest.param(check_hrefs, ("doc.md",), {"path_config": "c.json"}, id="hrefs_config"),
        pytest.param(sanitize_bibtex, ("refs.bib",), {"path_config": "c.toml"}, id="bib_config"),
        pytest.param(convert_markdown, ("doc.md",), {"paths_css": ["a.css", "b.txt"]}, id="css"),
        pytest.param(compile_latex, ("doc.tex",), {"path_info": "i.txt"}, id="latex_info"),
        pytest.param(compile_tectonic, ("doc.tex",), {"path_info": "i.txt"}, id="tectonic_info"),
        pytest.param(compile_typst, ("doc.typ",), {"path_info": "i.txt"}, id="typst_info"),
        pytest.param(
            compile_typst, ("doc.typ",), {"sys_input_paths": {"a": "x/"}}, id="typst_path_dir"
        ),
        pytest.param(convert_inkscape, ("fig.svg",), {"path_info": "i.txt"}, id="inkscape_info"),
        pytest.param(convert_markdown, ("doc.md",), {"path_info": "i.txt"}, id="markdown_info"),
        pytest.param(convert_weasyprint, ("doc.html",), {"path_info": "i.txt"}, id="weasy_info"),
        pytest.param(flatten_latex, ("doc.tex",), {"path_info": "i.txt"}, id="flatten_info"),
        pytest.param(
            rasterize_pdf, ("doc.pdf", "out/"), {"path_info": "i.txt"}, id="rasterize_info"
        ),
    ],
)
def test_path_error(run_calls: list[RunCall], func, args: tuple, kwargs: dict[str, Any]):
    """An invalid path argument raises a `PathError` without defining a step."""
    with pytest.raises(PathError):
        func(*args, **kwargs)
    assert run_calls == []


@pytest.mark.parametrize(
    ("func", "args", "kwargs"),
    [
        pytest.param(cat_pdf, ([], "out.pdf"), {}, id="cat_pdf_empty"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"": 1}}, id="compile_typst"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {1: 1}}, id="typst_key"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"a=b": 1}}, id="typst_eq"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"a ": 1}}, id="typst_ks"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"-x": 1}}, id="typst_dash"),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"a": " 1"}}, id="typst_vs"),
        pytest.param(
            compile_typst, ("doc.typ",), {"sys_inputs": types.SimpleNamespace(a=1)}, id="typst_ns"
        ),
        pytest.param(compile_typst, ("doc.typ",), {"sys_inputs": {"a": [1]}}, id="typst_val"),
        pytest.param(
            compile_typst, ("doc.typ",), {"sys_inputs": {"a": pathlib.Path("a")}}, id="typst_path"
        ),
        pytest.param(
            compile_typst, ("doc.typ",), {"sys_input_paths": {"a": 1}}, id="typst_path_val"
        ),
        pytest.param(
            compile_typst,
            ("doc.typ",),
            {"sys_inputs": {"a": 1}, "sys_input_paths": {"a": "x"}},
            id="typst_path_dup",
        ),
        pytest.param(rasterize_pdf, ("doc.pdf", "out/"), {"resolution": 0}, id="rasterize_pdf_res"),
        pytest.param(
            rasterize_pdf, ("doc.pdf", "out.png"), {"quality": 0}, id="rasterize_pdf_qual"
        ),
        pytest.param(sanitize_bibtex, ("refs.bib", "out/"), {"fix": True}, id="bibtex_dest_fix"),
        pytest.param(sanitize_bibtex, ("refs.bib",), {"optional": True}, id="bibtex_optional"),
        pytest.param(
            sanitize_bibtex, ("refs.bib",), {"fix": True, "optional": True}, id="bibtex_fix_opt"
        ),
    ],
)
def test_stepup_error(run_calls: list[RunCall], func, args: tuple, kwargs: dict[str, Any]):
    """An invalid argument other than a path raises a `StepUpError`, which is no `PathError`."""
    with pytest.raises(StepUpError) as excinfo:
        func(*args, **kwargs)
    assert not isinstance(excinfo.value, PathError)
    assert run_calls == []


def test_compile_latex_suffix_any_case(run_calls: list[RunCall]):
    compile_latex("Paper.TEX")
    (call,) = run_calls
    assert call.kwargs["out"] == ["Paper.pdf", "Paper.aux", "Paper.fls"]
    assert parse_command(call).tex == "Paper.TEX"


def test_sanitize_bibtex_check(run_calls: list[RunCall]):
    sanitize_bibtex("refs.bib", path_config="sanitize_bibtex.yaml")
    (call,) = run_calls
    assert call.command == "sr-sanitize-bibtex refs.bib --config=sanitize_bibtex.yaml"
    assert call.kwargs["out"] == []
    args = parse_command(call)
    assert args.path_out is None
    assert not args.fix
    assert args.config == "sanitize_bibtex.yaml"


def test_sanitize_bibtex_fix(run_calls: list[RunCall]):
    sanitize_bibtex("refs.bib", fix=True, path_config="sanitize_bibtex.yaml")
    (call,) = run_calls
    assert call.command == "sr-sanitize-bibtex refs.bib --fix --config=sanitize_bibtex.yaml"
    assert call.kwargs["out"] == []
    args = parse_command(call)
    assert args.path_out is None
    assert args.fix


def test_sanitize_bibtex_dest(run_calls: list[RunCall]):
    sanitize_bibtex("refs.bib", "clean/")
    (call,) = run_calls
    assert call.command == "sr-sanitize-bibtex refs.bib clean/refs.bib"
    assert call.kwargs["out"] == ["clean/refs.bib"]
    assert parse_command(call).path_out == "clean/refs.bib"


def test_sanitize_bibtex_dest_checked_first(run_calls: list[RunCall]):
    """`dest` is checked right after the BibTeX file, as in the other functions."""
    with pytest.raises(PathError, match="`dest` must have"):
        sanitize_bibtex("refs.bib", "out.txt", paths_cites="p.log", path_config="c.toml")


@pytest.mark.parametrize(
    ("paths_cites", "expected"),
    [
        ("paper.aux", ["paper.aux"]),
        (pathlib.Path("paper.aux"), ["paper.aux"]),
        (["si.aux", pathlib.Path("my paper.aux")], ["my paper.aux", "si.aux"]),
        ({"si.aux", "paper.aux"}, ["paper.aux", "si.aux"]),
        (frozenset(["si.aux", "paper.aux"]), ["paper.aux", "si.aux"]),
        (["si.aux", "paper.aux", "si.aux"], ["paper.aux", "si.aux"]),
    ],
)
def test_sanitize_bibtex_cites(
    run_calls: list[RunCall], paths_cites: StrPath | list[StrPath], expected: list[str]
):
    """The citation files are sorted and deduplicated, because their order has no effect."""
    sanitize_bibtex("refs.bib", paths_cites=paths_cites)
    (call,) = run_calls
    assert call.command == f"sr-sanitize-bibtex refs.bib --cites {shlex.join(expected)}"
    assert call.kwargs["inp"] == ["refs.bib", *expected]
    args = parse_command(call)
    assert args.cites == expected


def test_sanitize_bibtex_no_cites(run_calls: list[RunCall]):
    sanitize_bibtex("refs.bib", paths_cites=[])
    (call,) = run_calls
    assert call.command == "sr-sanitize-bibtex refs.bib"
    assert parse_command(call).cites == []


@pytest.mark.parametrize(
    ("func", "args", "kwargs", "command", "inp", "out", "env"),
    [
        pytest.param(
            add_notes_pdf,
            ("${PDF}", "${NOTES}", "${OUT}"),
            {},
            "sr-add-notes-pdf doc.pdf notes.pdf out/doc.pdf",
            ["doc.pdf", "notes.pdf"],
            "out/doc.pdf",
            {"PDF", "NOTES", "OUT"},
            id="add_notes_pdf",
        ),
        pytest.param(
            cat_pdf,
            (["a.pdf", "${PDF}"], "${CAT}"),
            {},
            "sr-cat-pdf a.pdf doc.pdf out/all.pdf",
            ["a.pdf", "doc.pdf"],
            "out/all.pdf",
            {"PDF", "CAT"},
            id="cat_pdf",
        ),
        pytest.param(
            check_hrefs,
            ("${MD}",),
            {"path_config": "${CONFIG}"},
            "sr-check-hrefs doc.md --config=hrefs.yaml",
            ["doc.md", "hrefs.yaml"],
            None,
            {"MD", "CONFIG"},
            id="check_hrefs",
        ),
        pytest.param(
            compile_typst,
            ("doc.typ",),
            {"inp": "${SVG}"},
            "sr-compile-typst doc.typ doc.pdf",
            ["doc.typ", "fig.svg"],
            ["doc.pdf"],
            {"SVG"},
            id="compile_typst",
        ),
        pytest.param(
            compile_typst,
            ("doc.typ",),
            {"sys_input_paths": {"fig": "${SVG}"}},
            "sr-compile-typst doc.typ doc.pdf --sys-input-path fig=fig.svg",
            ["doc.typ", "fig.svg"],
            ["doc.pdf"],
            {"SVG"},
            id="compile_typst_sys_input_paths",
        ),
        pytest.param(
            convert_markdown,
            ("${MD}",),
            {"paths_css": "${CSS}"},
            "sr-convert-markdown doc.md doc.html --css style.css",
            ["doc.md", "style.css"],
            ["doc.html"],
            {"MD", "CSS"},
            id="convert_markdown",
        ),
        pytest.param(
            diff_latex,
            ("old.tex", "${SRC}", "${OUT}"),
            {},
            "sr-diff-latex old.tex doc.tex out/doc.tex",
            ["old.tex", "doc.tex"],
            "out/doc.tex",
            {"SRC", "OUT"},
            id="diff_latex",
        ),
        pytest.param(
            flatten_latex,
            ("${SRC}",),
            {},
            "sr-flatten-latex doc.tex doc-flat.tex",
            ["doc.tex"],
            ["doc-flat.tex"],
            {"SRC"},
            id="flatten_latex",
        ),
        pytest.param(
            flatten_latex,
            ("doc.tex", "${OUT}"),
            {},
            "sr-flatten-latex doc.tex out/doc.tex",
            ["doc.tex"],
            ["out/doc.tex"],
            {"OUT"},
            id="flatten_latex_dest",
        ),
        pytest.param(
            nup_pdf,
            ("${PDF}", "${OUT}"),
            {},
            "sr-nup-pdf doc.pdf out/doc.pdf",
            "doc.pdf",
            "out/doc.pdf",
            {"PDF", "OUT"},
            id="nup_pdf",
        ),
        pytest.param(
            rasterize_pdf,
            ("${PDF}", "${OUT}"),
            {},
            "sr-rasterize-pdf doc.pdf out/doc.pdf",
            "doc.pdf",
            ["out/doc.pdf"],
            {"PDF", "OUT"},
            id="rasterize_pdf",
        ),
        pytest.param(
            unplot,
            ("${SVG}", "${OUT}"),
            {},
            "sr-unplot fig.svg out/fig.json",
            "fig.svg",
            "out/fig.json",
            {"SVG", "OUT"},
            id="unplot",
        ),
    ],
)
def test_env_vars(
    run_calls: list[RunCall],
    amend_calls: list[dict[str, Any]],
    monkeypatch,
    func,
    args: tuple,
    kwargs: dict[str, Any],
    command: str,
    inp: str | list[str],
    out: str | list[str] | None,
    env: set[str],
):
    """The variables are substituted before the paths are checked and the output is derived."""
    monkeypatch.setenv("SRC", "doc.tex")
    monkeypatch.setenv("PDF", "doc.pdf")
    monkeypatch.setenv("NOTES", "notes.pdf")
    monkeypatch.setenv("CAT", "out/all.pdf")
    monkeypatch.setenv("OUT", "out/")
    monkeypatch.setenv("SVG", "fig.svg")
    monkeypatch.setenv("MD", "doc.md")
    monkeypatch.setenv("CSS", "style.css")
    monkeypatch.setenv("CONFIG", "hrefs.yaml")
    func(*args, **kwargs)
    (call,) = run_calls
    assert call.command == command
    assert call.kwargs["inp"] == inp
    assert call.kwargs.get("out") == out
    assert amend_calls == [{"env": env}]
    args = parse_command(call)
    if out is not None:
        path_out = getattr(args, "path_out", args.dest)
        assert path_out == (out if isinstance(out, str) else out[0])


PROGRAM_PARAMS = [
    pytest.param(compile_latex, ("paper.tex",), "latex", id="latex"),
    pytest.param(compile_latex, ("paper.tex",), "bibtex", id="bibtex"),
    pytest.param(compile_tectonic, ("paper.tex",), "tectonic", id="tectonic"),
    pytest.param(compile_typst, ("doc.typ",), "typst", id="typst"),
    pytest.param(convert_inkscape, ("fig.svg", "fig.pdf"), "inkscape", id="inkscape"),
    pytest.param(diff_latex, ("old.tex", "new.tex", "diff.tex"), "latexdiff", id="latexdiff"),
]


@pytest.mark.parametrize("program", ["${TOOLS}/prog", "${ROOT}/bin/prog", "bin/../prog", "my prog"])
@pytest.mark.parametrize(("func", "args", "name"), PROGRAM_PARAMS)
def test_program_as_written(
    run_calls: list[RunCall],
    amend_calls: list[dict[str, Any]],
    func,
    args: tuple,
    name: str,
    program: str,
):
    """A program reaches the console script as written, without substitution or normalization."""
    func(*args, **{name: program})
    (call,) = run_calls
    assert f" --{name}={shlex.quote(program)}" in call.command
    assert getattr(parse_command(call), name) == program
    assert amend_calls == []


@pytest.mark.parametrize(("func", "args", "name"), PROGRAM_PARAMS)
def test_program_empty(run_calls: list[RunCall], func, args: tuple, name: str):
    with pytest.raises(StepUpError, match=rf"^`{name}` cannot be empty\.$"):
        func(*args, **{name: ""})
    assert run_calls == []
