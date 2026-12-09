# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Mark up the differences between two LaTeX sources with latexdiff."""

import argparse
import shlex
import sys
from collections.abc import Sequence

from stepup.core.api import getenv
from stepup.core.exceptions import StepUpError
from stepup.core.extapi import check_input_file, console_script, run_subprocess
from stepup.core.path import Path, check_dest_not_input, check_extension, make_path_out, to_slash

from .arguments import amend_program, getenv_split_args, split_args

__all__ = ("DEFAULT_LATEXDIFF_ARGS", "main")


DEFAULT_LATEXDIFF_ARGS = (
    "--append-context2cmd=abstract,supplementary,dataavailability,funding,"
    "authorcontributions,conflictsofinterest,abbreviations",
)
"""The extra arguments for latexdiff when `${STEPUP_REPORT_LATEXDIFF_ARGS}` is not set."""


@console_script("sr-diff-latex")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-diff-latex` console script."""
    args = parse_args(argv)
    check_input_file(args.old, "old")
    check_input_file(args.new, "new")
    if args.latexdiff is None:
        args.latexdiff = getenv("STEPUP_REPORT_LATEXDIFF", "latexdiff")
    if args.latexdiff_args is None:
        args.latexdiff_args = getenv_split_args(
            "STEPUP_REPORT_LATEXDIFF_ARGS", DEFAULT_LATEXDIFF_ARGS
        )
    # Without --no-label, latexdiff writes the modification times of the sources in the output.
    words = [amend_program(args.latexdiff), *args.latexdiff_args, args.old, args.new, "--no-label"]
    cp = run_subprocess(shlex.join(words))
    with open(args.path_out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(cp.stdout)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-diff-latex`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`
        and the words of `--latexdiff-args` in `latexdiff_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-diff-latex",
        description="Mark up the differences between two LaTeX sources with latexdiff.",
    )
    parser.add_argument(
        "old", type=Path, help="The old tex or bbl source, with the same extension as the new one."
    )
    parser.add_argument("new", type=Path, help="The new tex or bbl source.")
    parser.add_argument(
        "dest",
        type=to_slash,
        help="Output destination: a directory with a trailing slash, or a file. "
        "When it is a directory, the output has the name of the new source. "
        "A file must have the extension of the new source.",
    )
    parser.add_argument(
        "--latexdiff",
        help="The latexdiff executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_LATEXDIFF}, or latexdiff when the variable is not set.",
    )
    parser.add_argument(
        "--latexdiff-args",
        metavar="ARGS",
        help="Additional arguments for latexdiff, split like a shell command, "
        "e.g. --latexdiff-args=--type=CFONT. "
        "A value that starts with a dash must be given as --latexdiff-args=ARGS. "
        "The default is ${STEPUP_REPORT_LATEXDIFF_ARGS}, "
        f"or {shlex.join(DEFAULT_LATEXDIFF_ARGS)} when the variable is not set. "
        "The option --no-label is always added, to make the output reproducible.",
    )
    args = parser.parse_args(argv)
    try:
        extension = check_extension(args.new, (".tex", ".bbl"), "new")
        check_extension(args.old, extension, "old")
        args.path_out = make_path_out(args.new, args.dest, None, reject_existing_dir=True)
        check_dest_not_input([args.old], args.path_out)
        check_extension(args.path_out, extension, "dest")
        if args.latexdiff_args is not None:
            args.latexdiff_args = split_args(args.latexdiff_args, "--latexdiff-args")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


if __name__ == "__main__":
    sys.exit(main())
