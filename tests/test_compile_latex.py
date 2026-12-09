# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_latex."""

import shlex
import subprocess

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.path import Path
from stepup.report.compile_latex import main
from stepup.report.tool_env import LATEX_ENV_VARS


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], ["-shell-escape", "-halt-on-error"]),
        (["--latex-args="], []),
        (["--latex-args=-synctex=1"], ["-synctex=1"]),
    ],
)
def test_main_latex_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted `--latex-args` falls back to the variable, while an empty one adds nothing."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(shlex.split(command))
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", "-shell-escape -halt-on-error")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    main([path_tex, *option])
    # The aux file converges after the second run.
    expected = [
        "max_print_line=2147483647",
        "pdflatex",
        "-recorder",
        *extra,
        "-interaction=errorstopmode",
        "-file-line-error",
        "doc",
    ]
    assert commands == [expected, expected]


REJECTED_LATEX_ARGS = [
    "-interaction=nonstopmode",
    "--interaction=batchmode",
    "-int=scrollmode",
    "-interaction=errorstopmode",
    "-no-file-line-error",
    "--no-file-line-error",
    "-no-file-line-error-style",
    "-no-file-line",
    "-no-f",
]


@pytest.mark.parametrize("word", REJECTED_LATEX_ARGS)
def test_main_rejected_latex_args_option(monkeypatch, capsys, path_tmp: Path, word: str):
    """Options that override those needed to locate an error are rejected in `--latex-args`."""
    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", None)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        main([path_tex, f"--latex-args=-shell-escape {word}"])
    assert f"`--latex-args` must not contain {word!r}, because" in capsys.readouterr().err


@pytest.mark.parametrize("word", REJECTED_LATEX_ARGS)
def test_main_rejected_latex_args_env(monkeypatch, capsys, path_tmp: Path, word: str):
    """Options that override those needed to locate an error are rejected in the variable."""
    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", None)
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", f"-shell-escape {word}")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = f"^`STEPUP_REPORT_LATEX_ARGS` must not contain '{word}', because"
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


def test_main_bibtex_stem_with_space(monkeypatch, path_tmp: Path):
    """The stem of a source with a space in its name is one argument of BibTeX."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(shlex.split(command))
        for ext in "aux", "fls", "log", "bbl":
            (Path(workdir) / f"my doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_BIBTEX", "bibtex")
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", "")
    monkeypatch.chdir(path_tmp)
    (path_tmp / "refs.bib").write_text("", encoding="utf-8")
    path_tex = path_tmp / "my doc.tex"
    path_tex.write_text("\\documentclass{article}\n\\bibliography{refs}\n", encoding="utf-8")
    main([Path("my doc.tex")])
    assert ["bibtex", "my doc"] in commands


@pytest.mark.parametrize(
    ("source", "option", "expected"),
    [
        ("\\input{doc.bbl}\n", [], ["old", "old"]),
        ("\\input{doc.bbl}\n", ["--no-run-bibtex"], ["old", "old"]),
        ("\\bibliography{refs}\n", ["--no-run-bibtex"], ["old", "old"]),
        ("\\bibliography{refs}\n", [], [None, None, "new"]),
    ],
)
def test_main_old_bbl(
    monkeypatch, path_tmp: Path, source: str, option: list[str], expected: list[str | None]
):
    """An existing bbl file is removed only when BibTeX runs to write a new one."""
    seen = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        path_bbl = Path(workdir) / "doc.bbl"
        seen.append(path_bbl.read_text(encoding="utf-8") if path_bbl.is_file() else None)
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        if shlex.split(command)[0] == "bibtex":
            path_bbl.write_text("new", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_BIBTEX", "bibtex")
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", "")
    monkeypatch.chdir(path_tmp)
    Path("refs.bib").write_text("", encoding="utf-8")
    Path("doc.bbl").write_text("old", encoding="utf-8")
    Path("doc.tex").write_text("\\documentclass{article}\n" + source, encoding="utf-8")
    main([Path("doc.tex"), *option])
    assert seen == expected


@pytest.mark.parametrize(
    ("latex", "bibtex", "expected_latex", "expected_bibtex"),
    [
        ("pdflatex", "bibtex", "pdflatex", "bibtex"),
        ("bin/mylatex", "./bin/mybibtex", "../bin/mylatex", "../bin/mybibtex"),
        ("sub/mylatex", "sub/mybibtex", "./mylatex", "./mybibtex"),
    ],
)
def test_main_local_executables(
    monkeypatch,
    path_tmp: Path,
    latex: str,
    bibtex: str,
    expected_latex: str,
    expected_bibtex: str,
):
    """Local executables are relative to the step, while LaTeX runs in the source directory."""
    calls = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        calls.append((shlex.split(command), workdir))
        for ext in "aux", "fls", "log", "bbl":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_BIBTEX", bibtex)
    monkeypatch.setenv("STEPUP_REPORT_LATEX_ARGS", "")
    monkeypatch.chdir(path_tmp)
    Path("sub").mkdir()
    Path("sub/refs.bib").write_text("", encoding="utf-8")
    # Outside a step, `amend()` requires the local executables to exist.
    for program in latex, bibtex:
        if "/" in program:
            Path(program).parent.makedirs_p()
            Path(program).touch()
    Path("sub/doc.tex").write_text(
        "\\documentclass{article}\n\\bibliography{refs}\n", encoding="utf-8"
    )
    main([Path("sub/doc.tex"), f"--latex={latex}"])
    assert all(workdir == "sub" for _, workdir in calls)
    assert calls[0][0][1] == expected_latex
    assert calls[1][0] == [expected_bibtex, "doc"]
    assert calls[2][0][1] == expected_latex


def test_main_failure_without_log(monkeypatch, capsys, path_tmp: Path):
    """The output of LaTeX is shown when it fails before it writes its log file."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "Unknown option.\n")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = (
        f"^pdflatex failed with exit status 1 without writing the log file {path_tmp}/doc.log."
    )
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


def test_main_env_deps(monkeypatch, capsys, path_tmp: Path):
    """The step depends on the variables of LaTeX, also when LaTeX fails."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.compile_latex")

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-latex", "exit status 1"):
        main([path_tex])
    assert sorted(amended_env) == sorted(LATEX_ENV_VARS)


def test_main_failure_with_log(monkeypatch, capsys, path_tmp: Path):
    """The error extracted from the log file is the message of the reported error."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        log = "(./doc.tex\n./doc.tex:3: Undefined control sequence.\nl.3 \\foo\n\n"
        (Path(workdir) / "doc.log").write_text(log, encoding="utf-8")
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = (
        f"^LaTeX error in ./doc.tex:3, see {path_tmp}/doc.log:\n"
        "./doc.tex:3: Undefined control sequence.\nl.3 \\\\foo\n"
    )
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.parametrize(
    ("env", "option", "nrun"),
    [
        (None, [], 5),
        ("3", [], 3),
        ("2", [], 2),
        ("3", ["--maxrep=2"], 2),
    ],
)
def test_main_maxrep(
    monkeypatch, capsys, path_tmp: Path, env: str | None, option: list[str], nrun: int
):
    """An omitted `--maxrep` falls back to the variable, or to 5 when it is not set."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        # The aux file changes in every run, so it never converges.
        for ext in "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        (Path(workdir) / "doc.aux").write_text(f"{len(commands)}\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.delenv("STEPUP_REPORT_LATEX_ARGS", raising=False)
    if env is None:
        monkeypatch.delenv("STEPUP_REPORT_LATEX_MAXREP", raising=False)
    else:
        monkeypatch.setenv("STEPUP_REPORT_LATEX_MAXREP", env)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = f"^The aux file {path_tmp}/doc.aux still changes after {nrun} LaTeX runs. "
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex, *option])
    assert len(commands) == nrun


@pytest.mark.parametrize("value", ["0", "1", "-5", "many"])
def test_main_invalid_env_maxrep(monkeypatch, capsys, path_tmp: Path, value: str):
    def fake_run_subprocess(command: str, workdir: str, check: bool):
        raise AssertionError("LaTeX must not run with an invalid variable.")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX_MAXREP", value)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with raises_reported_error(
        capsys, "sr-compile-latex", "^Invalid value of STEPUP_REPORT_LATEX_MAXREP: "
    ):
        main([path_tex])
