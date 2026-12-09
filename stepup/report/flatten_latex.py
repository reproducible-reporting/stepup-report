# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Flatten a LaTeX source by substituting the files included with `\input` and `\import`.

The included files are flattened recursively.
The command `\import{dir}{file}` is like `\input`,
except that paths in the included file are relative to `dir`.
The following commands are rewritten to be consistent with the location of the flattened output:

- `\includegraphics`
- `\thebibliography`
- `\verbatiminput`

This script is intentionally somewhat limited.
It expects that `\input` and `\import` commands are the only ones present on their line,
to avoid ambiguities.
If this is not the case, the script will fail.
The script also assumes the `\includegraphics`, `\thebibliography` and `\verbatiminput`
commands are contained within a single line.
"""

import argparse
import re
import sys
import tempfile
from collections.abc import Sequence
from typing import TextIO

from stepup.core.api import amend
from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    filter_dependencies,
    write_step_info,
)
from stepup.core.path import Path, check_extension, to_slash

from .arguments import make_path_out_flat
from .latex_deps import strip_latex_comment

__all__ = ("main",)


@console_script("sr-flatten-latex")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-flatten-latex` console script."""
    args = parse_args(argv)
    check_input_file(args.tex, "tex")
    if args.info is not None:
        check_in_step("--info")
    with tempfile.TemporaryDirectory("sr-latex-flat") as tmpdir:
        tmpdir = Path(tmpdir)
        path_flat_tmp = tmpdir / "flat.tex"
        with open(path_flat_tmp, "w", encoding="utf-8", newline="\n") as fh_out:
            error, inp_paths = flatten_latex(args.tex, fh_out, args.path_out.parent)
        amend(inp=filter_dependencies(inp_paths))
        if error is not None:
            raise ReportedError(error)
        path_flat_tmp.copy(args.path_out)
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-flatten-latex`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-flatten-latex",
        description="Flatten a LaTeX source "
        r"by substituting the files included with \input and \import.",
    )
    parser.add_argument("tex", type=Path, help="The main LaTeX source file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is {stem}-flat.tex next to the LaTeX source. "
        "When it is a directory, the output has the name of the LaTeX source. "
        "A file must have the extension .tex.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        r"including the files included with \input and \import, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.tex, ".tex", "tex")
        args.path_out = make_path_out_flat(args.tex, args.dest, reject_existing_dir=True)
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except PathError as exc:
        parser.error(str(exc))
    return args


def flatten_latex(
    path_tex: str, fh_out: TextIO, out_root: str, tex_root: str | None = None
) -> tuple[str | None, list[str]]:
    """Write a flattened LaTeX file.

    Parameters
    ----------
    path_tex
        The LaTeX source to be flattened,
        may be the main file or an included file in one of the recursions.
    fh_out
        The file object to write the flattened file to.
    out_root
        The directory of the output file, needed to fix relative paths.
    tex_root
        The directory with respect to which paths in the LaTeX source must be interpreted.

    Returns
    -------
    error
        A message that explains why the file could not be flattened, or `None` when it could.
    inp_paths
        A list of additional inputs used, up to the one that could not be flattened.
    """
    inp_paths = []
    path_tex = Path(path_tex)
    tex_root = path_tex.parent.normpath() if tex_root is None else Path(tex_root)
    error = None
    with open(path_tex, encoding="utf-8") as fh:
        for iline, line in enumerate(fh):
            # Reduce line to standard form
            stripped = strip_latex_comment(line).strip()
            stripped = stripped.replace(" ", "").replace("\t", "")

            # Try to find input or import
            sub_path_tex = None
            new_root = tex_root
            location = f"on line {iline + 1} of {str(path_tex)!r}"
            if r"\input{" in stripped:
                if stripped.startswith(r"\input{") and stripped.endswith("}"):
                    sub_path_tex = tex_root / stripped[7:-1]
                    if sub_path_tex.suffix == "":
                        sub_path_tex = sub_path_tex.with_suffix(".tex")
                else:
                    error = f"Could not parse '{stripped}' {location}."
            elif r"\import{" in stripped:
                if stripped.startswith(r"\import{") and "}{" in stripped and stripped.endswith("}"):
                    new_root, sub_path_tex = stripped[8:-1].split("}{")
                    new_root = (tex_root / new_root).normpath()
                    sub_path_tex = new_root / sub_path_tex
                    if sub_path_tex.suffix == "":
                        sub_path_tex = sub_path_tex.with_suffix(".tex")
                else:
                    error = f"Could not parse '{stripped}' {location}."

            # Handle result
            if sub_path_tex is not None:
                inp_paths.append(sub_path_tex)
                if not sub_path_tex.is_file():
                    error = f"Could not locate the input file {str(sub_path_tex)!r} {location}."
            if error is not None:
                break
            if sub_path_tex is not None:
                error, sub_inp_paths = flatten_latex(sub_path_tex, fh_out, out_root, new_root)
                inp_paths.extend(sub_inp_paths)
                if error is not None:
                    break
            else:
                fh_out.write(rewrite_line(line, tex_root, out_root))
    return error, inp_paths


RE_REWRITE = re.compile(
    r"(?P<comopt>\\(?:includegraphics|thebibliography|verbatiminput)"
    r"(?:\s*\[.*?])?\s*)\{(?P<path>.*?)}"
)


def rewrite_line(line: str, tex_root: Path, out_root: str) -> str:
    r"""Rewrite the path in a source line.

    Parameters
    ----------
    line
        A line of LaTeX source code, possibly containing ``\includegraphics``
        or ``\thebibliography`` commands that need fixing.
    tex_root
        The directory with respect to which paths in the LaTeX source should be interpreted.
    out_root
        The new directory,
        with respect to which paths in the rewritten LaTeX source must be interpreted.

    Returns
    -------
    fixed_line
        A line in which the paths are fixed.
    """

    def repl(m):
        old_path = Path(m.group("path"))
        # An absolute path does not depend on the location of the file that contains it,
        # and on Windows, it may lie on a drive from which no relative path to `out_root` exists.
        if old_path.isabs():
            return m.group(0)
        new_path = (tex_root / old_path).relpath(out_root).normpath()
        # Concatenation with a `Path` would pass the LaTeX command through the `Path` constructor,
        # which replaces its backslash on Windows.
        return f"{m.group('comopt')}{{{new_path}}}"

    return RE_REWRITE.sub(repl, line)


if __name__ == "__main__":
    sys.exit(main())
