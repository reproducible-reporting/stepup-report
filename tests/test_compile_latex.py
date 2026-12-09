# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.compile_latex."""

import os
import shlex
import subprocess
import sys

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.api import track_amend
from stepup.core.path import Path
from stepup.report.compile_latex import _digest_aux_files, _read_fls, main
from stepup.report.tool_env import BIBTEX_ENV_VARS, LATEX_ENV_VARS


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], []),
        (["--latex-args="], []),
        (["--latex-args=-synctex=1"], ["-synctex=1"]),
        (["--latex-args=-shell-escape -halt-on-error"], ["-shell-escape", "-halt-on-error"]),
    ],
)
def test_main_latex_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """The words of `--latex-args` are passed to LaTeX before the options of `sr-compile-latex`."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(shlex.split(command))
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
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
    "-jobname=x",
    "--output-directory=x",
    "-output-format=dvi",
    "--aux-directory=x",
    "-draftmode",
    "-no-pdf",
    "--no-c-style-errors",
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


@pytest.mark.parametrize("missing", ["aux", "fls"])
def test_main_missing_output(monkeypatch, capsys, path_tmp: Path, missing: str):
    """A successful LaTeX run that does not write the aux or fls file is reported."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        for ext in "aux", "fls", "log":
            if ext != missing:
                (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = f"^pdflatex succeeded without writing {path_tmp}/doc\\.{missing}\\."
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.parametrize(
    ("files", "match"),
    [
        ({"doc.fls": "OUTPUT doc.bcf\n", "doc.bcf": ""}, r"^LaTeX wrote \S*/doc\.bcf for biber, "),
        ({"doc.aux": "\\relax\n\\bibdata{refs}\n"}, r"^LaTeX wrote \\bibdata to \S*/doc\.aux, "),
        (
            {"doc.aux": "\\relax\n\\@input{chap.aux}\n", "chap.aux": "\\bibdata{refs}\n"},
            r"^LaTeX wrote \\bibdata to \S*/chap\.aux, ",
        ),
    ],
)
def test_main_unmade_bibliography(
    monkeypatch, capsys, path_tmp: Path, files: dict[str, str], match: str
):
    """A bibliography for which BibTeX does not run is only accepted with `--no-make-bbl`."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        for name, content in files.items():
            (Path(workdir) / name).write_text(content, encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-latex", match):
        main([path_tex])
    # The step fails right after the first LaTeX run.
    assert len(commands) == 1
    main([path_tex, "--no-make-bbl"])
    assert len(commands) == 3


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
    monkeypatch.chdir(path_tmp)
    (path_tmp / "refs.bib").write_text("", encoding="utf-8")
    path_tex = path_tmp / "my doc.tex"
    path_tex.write_text("\\documentclass{article}\n\\bibliography{refs.bib}\n", encoding="utf-8")
    main([Path("my doc.tex")])
    assert ["bibtex", "my doc"] in commands


@pytest.mark.parametrize("returncode", [0, 1, 2])
def test_main_bibtex_returncode(monkeypatch, capsys, path_tmp: Path, returncode: int):
    """BibTeX fails with exit status 2, while exit status 1 only reports warnings."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        for ext in "aux", "fls", "log":
            (Path(workdir) / f"doc.{ext}").write_text("", encoding="utf-8")
        if shlex.split(command)[0] == "bibtexu":
            (Path(workdir) / "doc.bbl").write_text("", encoding="utf-8")
            return subprocess.CompletedProcess(command, returncode, "", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_BIBTEX", "bibtexu")
    monkeypatch.chdir(path_tmp)
    Path("refs.bib").write_text("", encoding="utf-8")
    Path("doc.tex").write_text(
        "\\documentclass{article}\n\\bibliography{refs.bib}\n", encoding="utf-8"
    )
    if returncode == 2:
        with raises_reported_error(capsys, "sr-compile-latex", "bibtexu failed with exit status 2"):
            main([Path("doc.tex")])
    else:
        main([Path("doc.tex")])


@pytest.mark.parametrize(
    ("source", "option", "expected"),
    [
        ("\\input{doc.bbl}\n", [], ["old", "old"]),
        ("\\input{doc.bbl}\n", ["--no-make-bbl"], ["old", "old"]),
        ("\\bibliography{refs.bib}\n", ["--no-make-bbl"], ["old", "old"]),
        ("\\bibliography{refs.bib}\n", [], [None, None, "new"]),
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
    monkeypatch.chdir(path_tmp)
    Path("sub").mkdir()
    Path("sub/refs.bib").write_text("", encoding="utf-8")
    # Outside a step, `amend()` requires the local executables to exist.
    for program in latex, bibtex:
        if "/" in program:
            Path(program).parent.makedirs_p()
            Path(program).touch()
    Path("sub/doc.tex").write_text(
        "\\documentclass{article}\n\\bibliography{refs.bib}\n", encoding="utf-8"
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
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = (
        f"^pdflatex failed with exit status 1 without writing the log file {path_tmp}/doc.log."
    )
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.parametrize(
    ("source", "option", "expected"),
    [
        ("", [], LATEX_ENV_VARS),
        ("\\bibliography{refs.bib}\n", ["--no-make-bbl"], LATEX_ENV_VARS),
        ("\\bibliography{refs.bib}\n", [], LATEX_ENV_VARS + BIBTEX_ENV_VARS),
    ],
)
def test_main_env_deps(
    monkeypatch,
    capsys,
    path_tmp: Path,
    source: str,
    option: list[str],
    expected: tuple[str, ...],
):
    """The step depends on the variables of the programs it runs, also when they fail."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.compile_latex")

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.chdir(path_tmp)
    Path("refs.bib").write_text("", encoding="utf-8")
    Path("doc.tex").write_text(f"\\documentclass{{article}}\n{source}", encoding="utf-8")
    with raises_reported_error(capsys, "sr-compile-latex", "exit status 1"):
        main([Path("doc.tex"), *option])
    assert set(amended_env) == set(expected)


def test_main_failure_with_log(monkeypatch, capsys, path_tmp: Path):
    """The error extracted from the log file is the message of the reported error."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        log = "(./doc.tex\n./doc.tex:3: Undefined control sequence.\nl.3 \\foo\n\n"
        (Path(workdir) / "doc.log").write_text(log, encoding="utf-8")
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = (
        f"^LaTeX error in ./doc.tex:3, see {path_tmp}/doc.log:\n"
        "./doc.tex:3: Undefined control sequence.\nl.3 \\\\foo\n"
    )
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.parametrize(
    ("option", "nrun"), [([], 5), (["--max-runs=3"], 3), (["--max-runs=2"], 2)]
)
def test_main_max_runs(monkeypatch, capsys, path_tmp: Path, option: list[str], nrun: int):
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
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    message = f"^The aux files still change after {nrun} LaTeX runs: {path_tmp}/doc.aux. "
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex, *option])
    assert len(commands) == nrun


def test_read_fls(path_tmp: Path):
    """Paths in the fls file are relative to the working directory of LaTeX."""
    path_fls = path_tmp / "sub/doc.fls"
    path_fls.parent.mkdir()
    path_cls = path_tmp / "texmf/tex/latex/base/article.cls"
    path_fls.write_text(
        "PWD /somewhere\n"
        "INPUT doc.tex\n"
        "INPUT ../common/macros.tex\n"
        f"INPUT {path_cls}\n"
        "OUTPUT doc.log\n"
        "OUTPUT ./ch1.aux\n",
        encoding="utf-8",
    )
    inp, out = _read_fls(path_fls, path_tmp / "sub")
    assert inp == {path_tmp / "sub/doc.tex", path_tmp / "common/macros.tex", path_cls}
    assert out == {path_tmp / "sub/doc.log", path_tmp / "sub/ch1.aux"}


@pytest.mark.skipif(sys.platform != "win32", reason="Drive letters only exist on Windows.")
def test_read_fls_drive_letter(path_tmp: Path):
    """An absolute path with a lower-case drive letter, as TeX Live writes on Windows, is kept."""
    path_fls = path_tmp / "doc.fls"
    path_fls.write_text("INPUT c:/texlive/2026/texmf-dist/article.cls\n", encoding="utf-8")
    inp, out = _read_fls(path_fls, path_tmp)
    assert inp == {Path("C:/texlive/2026/texmf-dist/article.cls")}
    assert out == set()


def test_digest_aux_files(path_tmp: Path):
    r"""The aux files of `\include` are digested, also those in a subdirectory."""
    path_fls = path_tmp / "doc.fls"
    path_fls.write_text(
        "INPUT doc.tex\n"
        "INPUT ch1.aux\n"
        "OUTPUT doc.log\n"
        "OUTPUT doc.aux\n"
        "OUTPUT ch1.aux\n"
        "OUTPUT parts/ch2.aux\n"
        "OUTPUT missing.aux\n",
        encoding="utf-8",
    )
    (path_tmp / "doc.log").write_text("log\n", encoding="utf-8")
    (path_tmp / "doc.aux").write_text("\\@input{ch1.aux}\n", encoding="utf-8")
    (path_tmp / "ch1.aux").write_text("one\n", encoding="utf-8")
    (path_tmp / "parts").mkdir()
    (path_tmp / "parts/ch2.aux").write_text("two\n", encoding="utf-8")
    digests = _digest_aux_files(path_fls, path_tmp, path_tmp / "doc.aux")
    assert list(digests) == [path_tmp / "ch1.aux", path_tmp / "doc.aux", path_tmp / "parts/ch2.aux"]
    digests_before = digests
    (path_tmp / "parts/ch2.aux").write_text("changed\n", encoding="utf-8")
    digests = _digest_aux_files(path_fls, path_tmp, path_tmp / "doc.aux")
    assert digests != digests_before
    assert digests[path_tmp / "doc.aux"] == digests_before[path_tmp / "doc.aux"]


def test_digest_aux_files_main_not_recorded(path_tmp: Path):
    """The main aux file is digested even when the fls file does not list it."""
    path_fls = path_tmp / "doc.fls"
    path_fls.write_text("", encoding="utf-8")
    (path_tmp / "doc.aux").write_text("\\relax\n", encoding="utf-8")
    assert list(_digest_aux_files(path_fls, path_tmp, path_tmp / "doc.aux")) == [
        path_tmp / "doc.aux"
    ]


@pytest.mark.parametrize(("nconverge", "max_runs"), [(3, 5), (5, 5), (6, 5)])
def test_main_include_aux(monkeypatch, capsys, path_tmp: Path, nconverge: int, max_runs: int):
    """LaTeX runs until the aux file of an included file stops changing."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        workdir = Path(workdir)
        (workdir / "doc.fls").write_text(
            "OUTPUT doc.log\nOUTPUT doc.aux\nOUTPUT ch1.aux\n", encoding="utf-8"
        )
        (workdir / "doc.log").write_text("", encoding="utf-8")
        # The main aux file never changes, as with a label that moves to another page.
        (workdir / "doc.aux").write_text("\\@input{ch1.aux}\n", encoding="utf-8")
        version = min(len(commands), nconverge - 1)
        (workdir / "ch1.aux").write_text(f"{version}\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    path_tex = path_tmp / "doc.tex"
    path_tex.write_text("\\documentclass{article}\n", encoding="utf-8")
    argv = [path_tex, f"--max-runs={max_runs}"]
    if nconverge <= max_runs:
        main(argv)
        assert len(commands) == nconverge
    else:
        message = f"^The aux files still change after {max_runs} LaTeX runs: {path_tmp}/ch1.aux. "
        with raises_reported_error(capsys, "sr-compile-latex", message):
            main(argv)
        assert len(commands) == max_runs


@pytest.mark.parametrize("kind", ["vol", "out"])
def test_main_declared_generated_file(monkeypatch, path_tmp: Path, kind: str):
    """A file that LaTeX writes with shell escape and then reads is amended only as declared."""

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        workdir = Path(workdir)
        (workdir / "gen.txt").write_text("hello\n", encoding="utf-8")
        (workdir / "doc.fls").write_text(
            "INPUT doc.tex\nOUTPUT doc.log\nOUTPUT doc.aux\nINPUT gen.txt\n", encoding="utf-8"
        )
        for ext in "aux", "log":
            (workdir / f"doc.{ext}").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.chdir(path_tmp)
    path_tex = Path("doc.tex")
    path_tex.write_text(
        f"\\documentclass{{article}}\n%STEPUP {kind} gen.txt\n\\begin{{document}}\n"
        "\\immediate\\write18{echo hello > gen.txt}\n"
        "\\input{gen.txt}\n\\end{document}\n",
        encoding="utf-8",
    )
    with track_amend() as tracker:
        main([path_tex, "--latex-args=-shell-escape"])
    path_gen = Path("gen.txt")
    assert path_gen not in tracker.inp
    assert path_gen in getattr(tracker, kind)


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        ("latex", "pdflatex failed with exit status 1"),
        ("bibtex", "bibtex failed with exit status 2"),
        ("max_runs", "The aux files still change after 5 LaTeX runs"),
    ],
)
def test_main_failure_amends_inputs(
    monkeypatch, capsys, path_tmp: Path, failure: str, message: str
):
    """The files that LaTeX read are inputs of the step, also when the step fails."""
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        workdir = Path(workdir)
        program = "bibtex" if command.startswith("bibtex") else "latex"
        if program == "latex":
            (workdir / "doc.fls").write_text(
                "INPUT doc.tex\nINPUT mystyle.sty\nOUTPUT doc.log\nOUTPUT doc.aux\n",
                encoding="utf-8",
            )
            if failure == "latex":
                # A failure in the preamble, before LaTeX writes the aux and log files.
                return subprocess.CompletedProcess(command, 1, "", "")
            (workdir / "doc.log").write_text("", encoding="utf-8")
            # The aux file changes in every run, so it never converges.
            (workdir / "doc.aux").write_text(f"{len(commands)}\n", encoding="utf-8")
        elif failure == "bibtex":
            return subprocess.CompletedProcess(command, 2, "", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.setenv("STEPUP_REPORT_BIBTEX", "bibtex")
    monkeypatch.chdir(path_tmp)
    Path("refs.bib").write_text("", encoding="utf-8")
    Path("mystyle.sty").write_text("", encoding="utf-8")
    source = "\\bibliography{refs.bib}\n" if failure == "bibtex" else ""
    Path("doc.tex").write_text(f"\\documentclass{{article}}\n{source}", encoding="utf-8")
    with track_amend() as tracker, raises_reported_error(capsys, "sr-compile-latex", message):
        main([Path("doc.tex")])
    assert Path("mystyle.sty") in tracker.inp


def test_main_failure_after_earlier_run(monkeypatch, capsys, path_tmp: Path):
    r"""A file that an earlier run wrote is an output, also when a failed run only reads it.

    The second run fails before `\include`,
    so it reads the aux file of the included source without writing it again,
    and the main aux file only contains `\relax`.
    """
    commands = []

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        commands.append(command)
        workdir = Path(workdir)
        (workdir / "doc.log").write_text("", encoding="utf-8")
        if len(commands) == 1:
            (workdir / "doc.fls").write_text(
                "INPUT doc.tex\nINPUT mystyle.sty\n"
                "OUTPUT doc.log\nOUTPUT doc.aux\nOUTPUT ch1.aux\n",
                encoding="utf-8",
            )
            (workdir / "doc.aux").write_text("\\@input{ch1.aux}\n", encoding="utf-8")
            (workdir / "ch1.aux").write_text("\\relax\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, "", "")
        (workdir / "doc.fls").write_text(
            "INPUT doc.tex\nINPUT doc.aux\nINPUT ch1.aux\nINPUT mystyle.sty\n"
            "OUTPUT doc.log\nOUTPUT doc.aux\n",
            encoding="utf-8",
        )
        (workdir / "doc.aux").write_text("\\relax\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.chdir(path_tmp)
    Path("mystyle.sty").write_text("", encoding="utf-8")
    Path("doc.tex").write_text("\\documentclass{article}\n", encoding="utf-8")
    with track_amend() as tracker, raises_reported_error(capsys, "sr-compile-latex", "LaTeX"):
        main([Path("doc.tex")])
    assert len(commands) == 2
    assert tracker.inp == {Path("mystyle.sty")}
    assert tracker.out == {Path("ch1.aux")}
    assert tracker.vol == {Path("doc.log")}


def test_main_failure_file_of_earlier_build(monkeypatch, capsys, path_tmp: Path):
    r"""A file named after the source is no input when the run that reads it fails.

    Beamer reads its nav file from an earlier build at `\begin{document}`,
    and only writes it again at `\end{document}`, which a failed run does not reach.
    """

    def fake_run_subprocess(command: str, workdir: str, check: bool):
        workdir = Path(workdir)
        (workdir / "doc.log").write_text("", encoding="utf-8")
        (workdir / "doc.fls").write_text(
            "INPUT doc.tex\nINPUT mystyle.sty\nINPUT doc.nav\nOUTPUT doc.log\nOUTPUT doc.aux\n",
            encoding="utf-8",
        )
        (workdir / "doc.aux").write_text("\\relax\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", fake_run_subprocess)
    monkeypatch.setenv("STEPUP_REPORT_LATEX", "pdflatex")
    monkeypatch.chdir(path_tmp)
    Path("mystyle.sty").write_text("", encoding="utf-8")
    Path("doc.nav").write_text("", encoding="utf-8")
    Path("doc.tex").write_text("\\documentclass{beamer}\n", encoding="utf-8")
    with track_amend() as tracker, raises_reported_error(capsys, "sr-compile-latex", "LaTeX"):
        main([Path("doc.tex")])
    assert tracker.inp == {Path("mystyle.sty")}
    assert tracker.vol == {Path("doc.log")}


def test_main_not_utf8(monkeypatch, capsys, path_tmp: Path):
    """A LaTeX source that is not UTF-8 is reported before LaTeX runs."""
    monkeypatch.setattr("stepup.report.compile_latex.run_subprocess", None)
    path_tex = path_tmp / "doc.tex"
    path_tex.write_bytes(b"\\documentclass{article}\n\\usepackage[latin1]{inputenc}\n\xe9\n")
    message = r"'.*/doc\.tex' is not valid UTF-8: the byte 0xe9 on line 3, column 1"
    with raises_reported_error(capsys, "sr-compile-latex", message):
        main([path_tex])


@pytest.mark.skipif(sys.platform != "linux", reason="File names are bytes only on Linux.")
def test_read_fls_not_utf8(path_tmp: Path):
    """A file name that is not valid UTF-8 is kept as it is in the file system."""
    path_fls = path_tmp / "doc.fls"
    path_fls.write_bytes(b"INPUT caf\xe9.tex\nOUTPUT doc.log\n")
    inp, out = _read_fls(path_fls, path_tmp)
    assert inp == {path_tmp / os.fsdecode(b"caf\xe9.tex")}
    assert out == {path_tmp / "doc.log"}
