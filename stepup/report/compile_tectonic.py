# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Compile a LaTeX source to PDF with Tectonic.

The Tectonic command-line interface deviates quite a bit from the usual LaTeX compilers,
so it is easier to have a separate wrapper for it.
"""

import argparse
import contextlib
import re
import shlex
import sys
import tempfile
from collections.abc import Sequence

from stepup.core.api import amend, getenv
from stepup.core.converters import boolean
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    convert_env_var,
    filter_dependencies,
    run_subprocess,
    write_step_info,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .arguments import check_dest_dir, getenv_split_args, split_args
from .latex_deps import find_latex_roots

__all__ = ("main",)

MISSING_INPUT_PATTERN = re.compile(
    r"^error: (?:(?P<source>.+?):\d+: )?.*?`(?P<name>[^`]+)' not found", flags=re.MULTILINE
)
r"""Pattern for the missing input files that Tectonic reports on the standard error stream.

Only lines starting with `error: ` are considered.
As of Tectonic 0.17, a halted run also dumps the engine transcript to the same stream,
and the definition of `\@missingfileerror` quoted in it matches the same phrase.
The group `source` is the LaTeX source in which the error occurred, followed by a line number,
and the group `name` is the missing file as LaTeX names it.
"""


@console_script("sr-compile-tectonic")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-compile-tectonic` console script."""
    args = parse_args(argv)
    check_input_file(args.tex, "tex")
    if args.info is not None:
        check_in_step("--info")

    workdir, fn_tex = args.tex.splitpath()
    workdir = workdir.normpath()

    # Get the Tectonic executable
    if args.tectonic is None:
        args.tectonic = getenv("STEPUP_REPORT_TECTONIC", "tectonic")

    # Prepare the command to run Tectonic, which runs in `workdir`.
    tectonic_args = [args.tectonic, "-c", "minimal", fn_tex]
    outdir = None
    if args.dest is not None:
        outdir = Path(args.dest)
        # An absolute path is kept, because it may lie on another drive than `workdir` on Windows.
        outdir = outdir.normpath() if outdir.isabs() else outdir.relpath(workdir)
        if not outdir.endswith("/"):
            outdir += "/"
        tectonic_args.extend(["--outdir", outdir])
    if args.tectonic_args is None:
        args.tectonic_args = getenv_split_args("STEPUP_REPORT_TECTONIC_ARGS")
    tectonic_args.extend(args.tectonic_args)

    # Prepare keep_deps argument
    do_amend_deps = False
    if args.keep_deps is None:
        args.keep_deps = convert_env_var("STEPUP_REPORT_TECTONIC_KEEP_DEPS", "0", boolean)
        if args.keep_deps:
            do_amend_deps = True

    with contextlib.ExitStack() as stack:
        if args.keep_deps:
            # Remove any existing make-deps output from a previous run.
            path_dep = Path(args.tex.with_suffix(".dep")).normpath()
            path_dep.remove_p()
            if do_amend_deps:
                amend(out=path_dep)
            arg_dep = Path(fn_tex).with_suffix(".dep")
        else:
            # Use a temporary file for the make-deps output.
            path_dep = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "tectonic.dep"
            arg_dep = path_dep
        tectonic_args.extend(["--makefile-rules", arg_dep])

        # Run Tectonic in the directory of the tex file
        cp = run_subprocess(shlex.join(tectonic_args), workdir=workdir, check=False)
        sys.stdout.write(cp.stdout)
        # Get existing input files from the dependency file and amend.
        inp_paths = []
        if path_dep.is_file():
            with open(path_dep, encoding="utf-8") as fh:
                _, dep_inp = parse_makefile_rules(fh.read())
            if outdir is not None:
                dep_inp = strip_outdir(dep_inp, outdir, workdir)
            inp_paths.extend(workdir / path for path in dep_inp)
        else:
            print(f"Dependency file not created: {path_dep}.", file=sys.stderr)

    # Look for missing input files in the standard error stream and amend them.
    if cp.returncode != 0:
        inp_paths.extend(find_missing_inputs(cp.stderr, args.tex))
    sys.stderr.write(cp.stderr)
    inp_paths = filter_dependencies(inp_paths)
    amend(inp=inp_paths)

    if cp.returncode != 0:
        raise ReportedError(f"{args.tectonic} failed with exit status {cp.returncode}.")

    if args.info is not None:
        write_step_info(args.info, exclude=[path_dep] if args.keep_deps else [])


def find_missing_inputs(stderr: str, path_tex: Path) -> list[Path]:
    r"""Find the missing input files that Tectonic reports on the standard error stream.

    As of Tectonic 0.17.0, an error line starts with the LaTeX source in which it occurred,
    relative to the directory of the main file,
    and without the extension `.tex`, except for the main file.
    LaTeX names a missing file as written in that source,
    or, for the target of a command of the `import` package, relative to the main file.
    The name is resolved with the root directory of the source,
    as in [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources],
    unless only the path relative to the main file is a source read by the main file.
    LaTeX also searches other directories,
    so this is the most likely location for a file that another step builds,
    but not the only possible one.
    A source that is not found by following the main file
    is assumed to have the directory of the main file as its root.

    Parameters
    ----------
    stderr
        The standard error stream of Tectonic.
    path_tex
        The main LaTeX source.

    Returns
    -------
    inp_paths
        The missing input files, with paths that start like `path_tex`.
    """
    matches = list(MISSING_INPUT_PATTERN.finditer(stderr))
    if len(matches) == 0:
        return []
    workdir = path_tex.parent.normpath()
    # Only sources that exist are scanned, and Tectonic has just read all of them.
    roots = find_latex_roots(path_tex)
    inp_paths = []
    for match in matches:
        root = workdir
        source = match.group("source")
        if source is not None:
            path_source = (workdir / source).normpath()
            root = roots.get(path_source, roots.get(Path(f"{path_source}.tex"), workdir))
        name = match.group("name")
        path_inp = (root / name).normpath()
        path_main = (workdir / name).normpath()
        if path_inp not in roots and path_main in roots:
            path_inp = path_main
        inp_paths.append(path_inp)
    return inp_paths


def parse_makefile_rules(text: str) -> tuple[list[str], list[str]]:
    """Parse the Makefile rules written by Tectonic with `--makefile-rules`.

    As of Tectonic 0.17, the file names in these rules are neither quoted nor escaped,
    and they contain the native path separator, which is a backslash on Windows.
    Hence, file names with spaces are not supported.
    Outputs and inputs are separated by a colon followed by whitespace,
    so that the colon of a drive letter on Windows is not mistaken for the separator.

    Parameters
    ----------
    text
        The contents of the file with Makefile rules.

    Returns
    -------
    out_paths
        The outputs written by Tectonic.
    inp_paths
        The inputs read by Tectonic.
    """
    dep_out, dep_inp = re.split(r":\s", text.replace("\\\n", " "), maxsplit=1)
    return dep_out.split(), dep_inp.split()


def strip_outdir(inp_paths: list[str], outdir: str, workdir: Path) -> list[str]:
    r"""Remove the output directory from the inputs in the Makefile rules written by Tectonic.

    The name of an input is relative to the directory of the main file,
    but Tectonic writes it joined to the output directory given with `--outdir`,
    e.g. `out/chapter.tex` for `\input{chapter}` with `--outdir out/`.
    This was observed with Tectonic 0.17.0,
    and the code that writes these rules has not changed since Tectonic 0.2.
    The output directory is only removed when the remainder exists,
    so that an input inside the output directory is kept
    if a later version of Tectonic writes the inputs correctly.

    Parameters
    ----------
    inp_paths
        The inputs as written in the Makefile rules.
    outdir
        The output directory exactly as given to Tectonic with `--outdir`.
        It must end with a slash,
        so that Tectonic does not insert a native path separator before the name of an input.
    workdir
        The directory of the main file, in which Tectonic runs.

    Returns
    -------
    inp_paths
        The inputs relative to `workdir`, or absolute when Tectonic wrote them so.
    """
    result = []
    for path in inp_paths:
        if path.startswith(outdir):
            stripped = path[len(outdir) :]
            if (workdir / stripped).is_file():
                path = stripped
        result.append(path)
    return result


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-compile-tectonic`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`
        and the words of `--tectonic-args` in `tectonic_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-compile-tectonic",
        description="Compile a LaTeX source to PDF with Tectonic.",
    )
    parser.add_argument("tex", type=Path, help="The main LaTeX source file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted or a directory with a trailing slash. "
        "When omitted, the output is written next to the LaTeX source, with the extension .pdf. "
        "When it is a directory, the output has the name of the LaTeX source, "
        "with the extension .pdf.",
    )
    parser.add_argument(
        "--tectonic",
        help="The Tectonic executable, looked up in PATH unless it is a path. "
        "The default is ${STEPUP_REPORT_TECTONIC}, or tectonic when the variable is not set.",
    )
    parser.add_argument(
        "--keep-deps",
        help="Keep the dependency file after the compilation, "
        "instead of a temporary file that is removed after it is processed. "
        "The default is the boolean value of ${STEPUP_REPORT_TECTONIC_KEEP_DEPS}, "
        "or False when the variable is not set.",
        action=argparse.BooleanOptionalAction,
        default=None,
    )
    parser.add_argument(
        "--tectonic-args",
        metavar="ARGS",
        help="Additional arguments for Tectonic, split like a shell command. "
        "A value that starts with a dash must be given as --tectonic-args=ARGS. "
        "The default is ${STEPUP_REPORT_TECTONIC_ARGS}, "
        "or no additional arguments when the variable is not set.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "except for a kept dependency file, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.tex, ".tex", "tex")
        check_dest_dir(args.dest)
        args.path_out = make_path_out(args.tex, args.dest, ".pdf")
        if args.tectonic_args is not None:
            args.tectonic_args = split_args(args.tectonic_args, "--tectonic-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


if __name__ == "__main__":
    sys.exit(main())
