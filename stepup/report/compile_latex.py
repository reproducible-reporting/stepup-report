# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Compile a LaTeX source to PDF."""

import argparse
import io
import shlex
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import NoReturn

import attrs

from stepup.core.api import amend, get_amended_info, getenv
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    filter_dependencies,
    run_subprocess,
    write_step_info,
)
from stepup.core.hash import compute_file_digest
from stepup.core.path import Path, check_extension

from .arguments import (
    amend_program,
    check_latex_args,
    check_latex_max_runs,
    split_args,
)
from .bibtex_log import parse_bibtex_log, read_bibtex_log_files
from .latex_aux import parse_aux_argument
from .latex_deps import scan_latex_deps
from .latex_log import ErrorInfo, parse_latex_log
from .text_files import read_text_generated
from .tool_env import BIBTEX_ENV_VARS, LATEX_ENV_VARS

__all__ = ("main",)


@console_script("sr-compile-latex")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-compile-latex` console script."""
    args = parse_args(argv)
    check_input_file(args.tex, "tex")
    if args.info is not None:
        check_in_step("--info")
    if args.latex is None:
        args.latex = getenv("STEPUP_REPORT_LATEX", "pdflatex")

    workdir, fn_tex = args.tex.splitpath()
    workdir = workdir.normpath()
    # LaTeX runs in `workdir`, where it only needs `stem`.
    # Paths in this process are relative to the current directory and use `path_stem`.
    stem = fn_tex[:-4]
    path_stem = (workdir / stem).normpath()
    path_aux = Path(f"{path_stem}.aux")
    path_bbl = Path(f"{path_stem}.bbl")
    path_blg = Path(f"{path_stem}.blg")
    path_fls = Path(f"{path_stem}.fls")

    # Remove existing outputs from a previous run,
    # which could potentially conflict with the new tex source files.
    # In 99% of the cases, this is not a problem,
    # but sometimes LaTeX chokes on remnants in old outputs.
    exts_to_remove = ["log", "aux", "blg", "fls", "out", "toc", "nlo", "synctex.gz"]
    for ext in exts_to_remove:
        Path(f"{path_stem}.{ext}").remove_p()

    deps = scan_latex_deps(args.tex, do_amend=False)

    # Remove a bbl file from an earlier build, because BibTeX makes it again.
    if len(deps.bib) > 0 and args.make_bbl:
        path_bbl.remove_p()

    if len(deps.bib) == 0:
        amend(inp=deps.inp, out=deps.out, vol=deps.vol)
    elif args.make_bbl:
        amend(inp=deps.inp + deps.bib, out=[path_bbl, *deps.out], vol=deps.vol)
    else:
        amend(inp=[*deps.inp, path_bbl], out=deps.out, vol=deps.vol)
    amend(env=LATEX_ENV_VARS)

    skip = [args.tex.normpath(), path_aux, Path(f"{path_stem}.pdf")]
    if args.info is not None:
        skip.append(args.info.normpath())
    recorded = _RecordedFiles(workdir, path_stem, skip)

    # `parse_latex_log()` relies on the options after the extra arguments,
    # which come last because the last occurrence of an option wins
    # (observed with TeX Live 2026).
    # The largest value of `max_print_line` turns off the wrapping of lines in the log file.
    latex_prefix = "max_print_line=2147483647 "
    latex_words = [
        amend_program(args.latex, workdir),
        "-recorder",
        *args.latex_args,
        "-interaction=errorstopmode",
        "-file-line-error",
    ]
    aux_digest_hist = []
    run_bibtex = len(deps.bib) > 0 and args.make_bbl
    if run_bibtex:
        amend(env=BIBTEX_ENV_VARS)
        if args.bibtex is None:
            args.bibtex = getenv("STEPUP_REPORT_BIBTEX", "bibtex")

        # Run LaTeX once to generate the .aux file
        cp = run_subprocess(
            latex_prefix + shlex.join([*latex_words, "-draftmode", stem]),
            workdir=workdir,
            check=False,
        )
        recorded.collect(cp.returncode == 0)
        if cp.returncode != 0:
            recorded.amend()
            _report_failure(cp, args.latex, Path(f"{path_stem}.log"), parse_latex_log)
        _check_latex_outputs(args.latex, [path_aux, path_fls])
        aux_digest_hist.append(_digest_aux_files(path_fls, workdir, path_aux))

        bibtex = amend_program(args.bibtex, workdir)
        cp = run_subprocess(shlex.join([bibtex, stem]), workdir=workdir, check=False)
        # Also after a failure, so that a fix of a local style file reruns the step.
        if path_blg.is_file():
            _amend_bibtex_inputs(path_blg, path_fls, workdir)
        # Exit status 1 means that BibTeX only printed warnings, e.g. for a missing citation.
        # (Observed with bibtex8 and bibtexu of TeX Live 2026, while bibtex exits with 0.)
        if cp.returncode not in (0, 1):
            recorded.amend()
            _report_failure(cp, args.bibtex, path_blg, parse_bibtex_log)

    # Keep running LaTeX until the aux files converge.
    for irun in range(args.max_runs):
        cp = run_subprocess(
            latex_prefix + shlex.join([*latex_words, stem]), workdir=workdir, check=False
        )
        recorded.collect(cp.returncode == 0)
        if cp.returncode != 0:
            recorded.amend()
            _report_failure(cp, args.latex, Path(f"{path_stem}.log"), parse_latex_log)
        _check_latex_outputs(args.latex, [path_aux, path_fls])
        if irun == 0 and args.make_bbl and not run_bibtex:
            message = _describe_unmade_bibliography(path_stem, workdir)
            if message is not None:
                recorded.amend()
                raise ReportedError(message)
        aux_digest_hist.append(_digest_aux_files(path_fls, workdir, path_aux))
        if len(aux_digest_hist) > 1 and aux_digest_hist[-1] == aux_digest_hist[-2]:
            break
    else:
        recorded.amend()
        last, previous = aux_digest_hist[-1], aux_digest_hist[-2]
        changed = sorted(
            path for path in last.keys() | previous.keys() if last.get(path) != previous.get(path)
        )
        raise ReportedError(
            f"The aux files still change after {args.max_runs} LaTeX runs: "
            f"{', '.join(changed)}. "
            "Increase the `max_runs` argument of compile_latex() or the --max-runs option."
        )
    recorded.amend()

    if args.info is not None:
        write_step_info(args.info, exclude=[path_fls])


@attrs.define
class _RecordedFiles:
    r"""The files that the LaTeX runs of one `sr-compile-latex` command record in the fls file.

    Every LaTeX run overwrites the fls file, so the outputs are collected after each run.
    A failed run may read files that an earlier run wrote, without writing them again,
    e.g. the aux files of the sources included with `\include`
    when it fails before the first `\include`.
    """

    workdir: Path = attrs.field()
    """The directory in which LaTeX runs."""

    path_stem: Path = attrs.field()
    """The main LaTeX source without its extension, relative to the current directory."""

    skip: frozenset[Path] = attrs.field(converter=frozenset)
    """Files that are never amended, e.g. the main source and the PDF."""

    outputs: set[Path] = attrs.field(init=False, factory=set)
    """The outputs of all LaTeX runs so far, which need not exist."""

    complete: bool = attrs.field(init=False, default=True)
    """When `False`, the last LaTeX run failed, so it may have stopped before writing its files."""

    def collect(self, complete: bool):
        """Collect the outputs of the last LaTeX run.

        Parameters
        ----------
        complete
            When `False`, the run failed, and its fls and aux files may be incomplete or missing.
        """
        self.complete = complete
        path_fls = Path(f"{self.path_stem}.fls")
        if path_fls.is_file():
            self.outputs.update(_read_fls(path_fls, self.workdir)[1])
        path_aux = Path(f"{self.path_stem}.aux")
        if path_aux.is_file():
            # The aux files of the sources excluded by `\includeonly` are read but not written.
            # They are kept from an earlier build of this step, so they are outputs, not inputs.
            # Without declaring them, StepUp would remove them at the end of the build.
            self.outputs.update(_read_include_aux(path_aux, self.workdir))

    def amend(self):
        """Amend the inputs of the last LaTeX run and the outputs of all runs.

        The files that are already amended are skipped, e.g. those found in the sources,
        including the volatile files, which LaTeX may read after writing them with shell escape.
        """
        amended = get_amended_info()
        skip = self.skip | {*amended.inp, *amended.out, *amended.vol}
        path_fls = Path(f"{self.path_stem}.fls")
        inp = _read_fls(path_fls, self.workdir)[0] if path_fls.is_file() else set()
        inp -= skip | self.outputs
        if not self.complete:
            # A failed run may read a file from an earlier build of this step
            # and stop before it writes that file again,
            # e.g. the nav file of beamer, which is read at `\begin{document}`
            # and written at `\end{document}` (observed with TeX Live 2026).
            # As an input, StepUp would wait for that file instead of reporting the error.
            # Such files are assumed to be named after the main source.
            inp = {path for path in inp if not path.startswith(f"{self.path_stem}.")}
        # BibTeX and SyncTeX write files that LaTeX does not list in the fls file.
        unlisted = {Path(f"{self.path_stem}.blg"), Path(f"{self.path_stem}.synctex.gz")}
        out = {path for path in self.outputs | unlisted if path.is_file()} - skip
        # Both inputs and outputs must be filtered
        # because, strangely, LaTeX sometimes outputs files in the weirdest places,
        # e.g. in the TEXMF tree.
        inp = filter_dependencies(inp)
        out = filter_dependencies(out)
        # The other aux files, e.g. those of the files included with `\include`,
        # are regular outputs like the main aux file, so that other steps may use them as inputs,
        # which StepUp does not allow for volatile outputs.
        out_aux = [path for path in out if path.endswith(".aux")]
        out_vol = [path for path in out if not path.endswith(".aux")]
        amend(inp=inp, out=out_aux, vol=out_vol)


def _check_latex_outputs(program: str, paths: list[Path]):
    """Check that a successful LaTeX run wrote the files that `sr-compile-latex` reads afterwards.

    Parameters
    ----------
    program
        The LaTeX executable that was run.
    paths
        The files that the run must have written.

    Raises
    ------
    ReportedError
        When one of the files does not exist.
    """
    for path in paths:
        if not path.is_file():
            raise ReportedError(
                f"{program} succeeded without writing {path}. "
                "Extra arguments of LaTeX or a wrapper script may have changed "
                "the name or the location of its outputs."
            )


def _describe_unmade_bibliography(path_stem: Path, workdir: Path) -> str | None:
    r"""Describe a bibliography that the document has, but for which BibTeX does not run.

    With `--make-bbl`, the bbl file is never a source of the document,
    also when no bib files are detected and BibTeX does not run,
    so that detecting more bib files never turns a source into an output.
    A document that still has a bibliography is rejected,
    instead of reading a bbl file made otherwise or leaving the bibliography empty.

    Parameters
    ----------
    path_stem
        The main LaTeX source without its extension, relative to the current directory.
    workdir
        The directory in which LaTeX ran.

    Returns
    -------
    message
        The error message, or `None` when the last LaTeX run wrote neither a bcf file for biber
        nor a `\bibdata` line in the main aux file or the aux files that it loads.
    """
    path_aux = Path(f"{path_stem}.aux")
    path_bbl = Path(f"{path_stem}.bbl")
    path_bcf = Path(f"{path_stem}.bcf")
    remedy = (
        "To use a bbl file made in another way, e.g. with biber, "
        "pass `make_bbl=False` to compile_latex() or --no-make-bbl to sr-compile-latex."
    )
    _, out = _read_fls(Path(f"{path_stem}.fls"), workdir)
    if path_bcf in out:
        return (
            f"LaTeX wrote {path_bcf} for biber, which sr-compile-latex does not run, "
            f"so it cannot make {path_bbl}. {remedy}"
        )
    for path in (path_aux, *sorted(_read_include_aux(path_aux, workdir))):
        if not path.is_file():
            continue
        with io.StringIO(read_text_generated(path)) as fh:
            if any(line.startswith("\\bibdata{") for line in fh):
                return (
                    f"LaTeX wrote \\bibdata to {path}, "
                    "but no files of \\bibliography were found in the LaTeX sources, "
                    "so BibTeX does not run. "
                    "Their names may contain a macro, "
                    "or the document may use biblatex, which is not supported. "
                    "Write the names as plain text with their extension, "
                    f"e.g. \\bibliography{{refs.bib}}. {remedy}"
                )
    return None


def _amend_bibtex_inputs(path_blg: Path, path_fls: Path, workdir: Path):
    """Amend the local style and database files that BibTeX read as inputs.

    The fls file of LaTeX does not list the files that BibTeX reads.
    A file named in the log file that is not found in `workdir` comes from elsewhere,
    e.g. a style file in the TeX tree,
    and the files that `${STEPUP_PATH_FILTER}` does not retain are ignored.
    A file that the LaTeX run before BibTeX wrote is not an input,
    e.g. the bib file with the settings of the `achemso` class.

    Parameters
    ----------
    path_blg
        The log file written by BibTeX.
    path_fls
        The fls file written by the LaTeX run before BibTeX.
    workdir
        The directory in which BibTeX ran.
    """
    _, latex_out = _read_fls(path_fls, workdir)
    known = set(get_amended_info().inp) | latex_out
    paths = {(workdir / name).normpath() for name in read_bibtex_log_files(path_blg)}
    paths = {path for path in paths if path not in known and path.is_file()}
    amend(inp=sorted(filter_dependencies(paths)))


def _read_fls(path_fls: Path, workdir: Path) -> tuple[set[Path], set[Path]]:
    """Read the files that a LaTeX run recorded with the `-recorder` option.

    Parameters
    ----------
    path_fls
        The fls file written by LaTeX.
    workdir
        The directory in which LaTeX ran.
        Relative paths in the fls file are relative to this directory.

    Returns
    -------
    inp
        The normalized paths of the files that LaTeX read.
    out
        The normalized paths of the files that LaTeX wrote.
    """
    inp = set()
    out = set()
    with io.StringIO(read_text_generated(path_fls)) as fh:
        for line in fh:
            if line.startswith("INPUT "):
                inp.add((workdir / line[6:].strip()).normpath())
            elif line.startswith("OUTPUT "):
                out.add((workdir / line[7:].strip()).normpath())
    return inp, out


def _read_include_aux(path_aux: Path, workdir: Path) -> set[Path]:
    r"""Read the aux files of the sources included with `\include` from the main aux file.

    LaTeX writes a line `\@input{file.aux}` in the main aux file
    for every source included with `\include`, also when `\includeonly` excludes it.
    The same holds for the commands of the `import` and `subfiles` packages
    that follow the rules of `\include`, e.g. `\includefrom` and `\subfileinclude`.
    The name in this line is the one that LaTeX uses,
    which may differ from the path of the source.
    For example, the `import` package drops the directory of an `\include{file.tex}`
    in a file read with `\subimport` when `file.tex` exists elsewhere in the search path,
    e.g. `x.tex` in the TeX distribution
    (observed with version 6.2 of the `import` package in TeX Live 2026).

    Parameters
    ----------
    path_aux
        The main aux file.
    workdir
        The directory in which LaTeX ran.
        Relative paths in the aux file are relative to this directory.

    Returns
    -------
    include_aux
        The normalized paths of the aux files, which need not exist.
    """
    include_aux = set()
    with io.StringIO(read_text_generated(path_aux)) as fh:
        for line in fh:
            name = parse_aux_argument("@input", line)
            if name is not None:
                include_aux.add((workdir / name).normpath())
    return include_aux


def _digest_aux_files(path_fls: Path, workdir: Path, path_aux: Path) -> dict[Path, bytes]:
    r"""Compute the digests of the aux files written by a LaTeX run.

    Besides the main aux file, LaTeX writes one aux file for every file included with `\include`,
    which holds the labels and table of contents entries of that file.

    Parameters
    ----------
    path_fls
        The fls file written by LaTeX.
    workdir
        The directory in which LaTeX ran.
    path_aux
        The main aux file, which is included also when the fls file does not list it.

    Returns
    -------
    digests
        The digest of every aux file that exists, with its path as key.
    """
    _, out = _read_fls(path_fls, workdir)
    paths = {path_aux, *(path for path in out if path.endswith(".aux"))}
    return {path: compute_file_digest(path) for path in sorted(paths) if path.is_file()}


def _report_failure(
    cp: subprocess.CompletedProcess,
    program: str,
    path_log: Path,
    parse_log: Callable[[str], ErrorInfo],
) -> NoReturn:
    """Report a failed run of LaTeX or BibTeX, with the error found in its log file.

    Parameters
    ----------
    cp
        The result of the failed run.
    program
        The executable that was run.
    path_log
        The log file that the program writes.
    parse_log
        The function that extracts the error from the log file.

    Raises
    ------
    ReportedError
        Always, with the error extracted from the log file.
        When the program did not write the log file,
        e.g. because it does not accept its arguments,
        the message says so instead,
        and the output of the program is printed first,
        because it then holds the only explanation.
    """
    if not path_log.is_file():
        print(cp.stdout, end="")
        print(cp.stderr, end="", file=sys.stderr)
        raise ReportedError(
            f"{program} failed with exit status {cp.returncode} "
            f"without writing the log file {path_log}."
        )
    raise ReportedError(parse_log(path_log).describe(path_log))


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-compile-latex`.

    Returns
    -------
    args
        The arguments, with the words of `--latex-args` in `latex_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-compile-latex",
        description="Compile a LaTeX source to PDF.",
    )
    parser.add_argument("tex", type=Path, help="The main LaTeX source file.")
    parser.add_argument(
        "--make-bbl",
        default=True,
        action=argparse.BooleanOptionalAction,
        help="Make the bbl file with BibTeX if the document uses bib files. "
        "The script fails when the document has a bibliography for which BibTeX does not run, "
        "e.g. with biblatex. "
        "With --no-make-bbl, no bbl file is made and an existing one is used instead.",
    )
    parser.add_argument(
        "--max-runs",
        type=int,
        default=5,
        help="The maximum number of LaTeX runs until the aux files stop changing, "
        "not counting the draft-mode run that precedes the auxiliary programs, "
        "such as BibTeX, when any of them run. "
        "The step fails when the aux files still change after these runs. "
        "At least 2, because the aux files of two consecutive runs are compared. "
        "The default is 5.",
    )
    parser.add_argument(
        "--latex",
        help="The LaTeX executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_LATEX}, or pdflatex when the variable is not set.",
    )
    parser.add_argument(
        "--bibtex",
        help="The BibTeX executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_BIBTEX}, or bibtex when the variable is not set. "
        "Not allowed with --no-make-bbl, because BibTeX does not run then.",
    )
    parser.add_argument(
        "--latex-args",
        metavar="ARGS",
        default="",
        help="Additional arguments for every run of LaTeX, split like a shell command, "
        "e.g. --latex-args=-shell-escape. "
        "A value that starts with a dash must be given as --latex-args=ARGS. "
        "The options -interaction, -no-file-line-error "
        "and -no-c-style-errors of MiKTeX are not allowed, "
        "because LaTeX always runs with -interaction=errorstopmode and -file-line-error "
        "to locate errors. "
        "Options that change the name, the location or the format of the outputs "
        "are not allowed either: -jobname, -output-directory, -output-format, -draftmode, "
        "-no-pdf of XeTeX, and -aux-directory and -job-name of MiKTeX. "
        "Files that LaTeX writes with -shell-escape and reads afterwards "
        "must be declared in the LaTeX source with %%STEPUP vol or %%STEPUP out.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "except for the fls file, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.tex, ".tex", "tex")
        check_latex_max_runs(args.max_runs, "--max-runs")
        if not args.make_bbl and args.bibtex is not None:
            raise StepUpError("`--bibtex` does not apply with `--no-make-bbl`.")
        args.latex_args = split_args(args.latex_args, "--latex-args")
        check_latex_args(args.latex_args, "--latex-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


if __name__ == "__main__":
    sys.exit(main())
