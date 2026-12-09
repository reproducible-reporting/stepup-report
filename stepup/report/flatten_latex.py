# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Flatten a LaTeX source by substituting the files it includes.

The files included with `\input`, `\import`, `\include`, `\subfile` and `\subfileinclude`
are flattened recursively.
The command `\import{dir}{file}` is like `\input`,
except that paths in the included file are relative to `dir`.
The command `\include{file}` is replaced by the flattened file between two `\clearpage` commands,
which gives the same document as LaTeX when all files are included.
Because a flattened file has no separate `.aux` file for each included file,
`\includeonly` cannot be flattened and is an error,
and the hooks `include/before`, `include/end` and `include/after` are not executed.
As in LaTeX, an `\include` in a file included with `\include` is an error.

The commands `\subfile` and `\subfileinclude` of the `subfiles` package
are replaced by the body of the subfile between `\begingroup` and `\endgroup`,
which is what LaTeX reads in the main document.
As with `\import`, paths in the body are relative to the directory of the subfile,
and `\subfix{path}` is replaced by the rewritten path.
`\subfileinclude` also gets the two `\clearpage` commands of `\include`.
A subfile must contain `\documentclass`, `\begin{document}` and `\end{document}`,
each on a line of its own, with only comments before `\documentclass`.
The option `v1` of the `subfiles` package is not supported,
and a file with the class `subfiles` cannot be flattened on its own.

The following commands are rewritten to be consistent with the location of the flattened output:

- `\includegraphics`
- `\thebibliography`
- `\verbatiminput`

This script is intentionally somewhat limited.
It expects that `\input`, `\import`, `\include`, `\subfile` and `\subfileinclude` commands
are the only ones present on their line, to avoid ambiguities.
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
        r"by substituting the files included with \input, \import, \include, \subfile "
        r"and \subfileinclude.",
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
        r"including the files included with \input, \import, \include, \subfile "
        r"and \subfileinclude, "
        "useful for archiving. "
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
    path_tex: str,
    fh_out: TextIO,
    out_root: str,
    tex_root: str | None = None,
    *,
    in_include: bool = False,
    subfile: bool = False,
) -> tuple[str | None, list[str]]:
    r"""Write a flattened LaTeX file.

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
    in_include
        When `True`, `path_tex` is read by an `\include`, directly or through `\input`,
        so another `\include` in it is an error.
    subfile
        When `True`, `path_tex` is included with `\subfile` or `\subfileinclude`,
        so only the lines between `\begin{document}` and `\end{document}` are written.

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
    # The part of a subfile being read: "class" before `\documentclass`,
    # "preamble" up to `\begin{document}`, "body" up to `\end{document}`, and "end" after it.
    # Lines of other files are all in the "body".
    part = "class" if subfile else "body"
    with open(path_tex, encoding="utf-8") as fh:
        for iline, line in enumerate(fh):
            # Reduce line to standard form
            stripped = strip_latex_comment(line).strip()
            stripped = stripped.replace(" ", "").replace("\t", "")
            location = f"on line {iline + 1} of {str(path_tex)!r}"

            # Skip the parts of a subfile that LaTeX skips in the main document.
            if part == "class":
                if stripped == "":
                    continue
                if not stripped.startswith(r"\documentclass"):
                    error = (
                        f"Could not flatten '{stripped}' {location}, "
                        r"because a subfile must start with \documentclass."
                    )
                    break
                part = "preamble"
            if part == "preamble":
                if r"\begin{document}" in stripped:
                    if stripped != r"\begin{document}":
                        error = f"Could not parse '{stripped}' {location}."
                        break
                    part = "body"
                continue
            if part == "end":
                continue
            if subfile and r"\end{document}" in stripped:
                if stripped != r"\end{document}":
                    error = f"Could not parse '{stripped}' {location}."
                    break
                part = "end"
                continue

            # Try to find input or import
            sub_path_tex = None
            new_root = tex_root
            is_include = False
            is_subfile = False
            if r"\input{" in stripped:
                if stripped.startswith(r"\input{") and stripped.endswith("}"):
                    sub_path_tex = tex_root / stripped[7:-1]
                    if sub_path_tex.suffix == "":
                        sub_path_tex = sub_path_tex.with_suffix(".tex")
                else:
                    error = f"Could not parse '{stripped}' {location}."
            elif r"\include{" in stripped or r"\subfileinclude{" in stripped:
                command = r"\include{" if r"\include{" in stripped else r"\subfileinclude{"
                if not (stripped.startswith(command) and stripped.endswith("}")):
                    error = f"Could not parse '{stripped}' {location}."
                elif in_include:
                    error = (
                        f"Could not flatten '{stripped}' {location}, "
                        r"because \include cannot be nested."
                    )
                else:
                    name = stripped[len(command) : -1]
                    is_include = True
                    is_subfile = command == r"\subfileinclude{"
                    if is_subfile:
                        # Paths in a subfile are relative to its directory, as with \subimport.
                        subdir, _, name = name.rpartition("/")
                        new_root = (tex_root / subdir).normpath()
                    # Unlike \input, \include appends `.tex` even when the name contains a dot.
                    sub_path_tex = new_root / (name if name.endswith(".tex") else f"{name}.tex")
            elif r"\subfile{" in stripped:
                if stripped.startswith(r"\subfile{") and stripped.endswith("}"):
                    subdir, _, name = stripped[9:-1].rpartition("/")
                    new_root = (tex_root / subdir).normpath()
                    sub_path_tex = new_root / name
                    if sub_path_tex.suffix == "":
                        sub_path_tex = sub_path_tex.with_suffix(".tex")
                    is_subfile = True
                else:
                    error = f"Could not parse '{stripped}' {location}."
            elif r"\includeonly{" in stripped:
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    r"because a flattened file contains every file included with \include."
                )
            elif r"\import{" in stripped:
                if stripped.startswith(r"\import{") and "}{" in stripped and stripped.endswith("}"):
                    new_root, sub_path_tex = stripped[8:-1].split("}{")
                    new_root = (tex_root / new_root).normpath()
                    sub_path_tex = new_root / sub_path_tex
                    if sub_path_tex.suffix == "":
                        sub_path_tex = sub_path_tex.with_suffix(".tex")
                else:
                    error = f"Could not parse '{stripped}' {location}."
            elif stripped.startswith(r"\documentclass") and stripped.endswith("{subfiles}"):
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    "because a subfile cannot be flattened on its own. "
                    "Flatten its main file instead."
                )
            elif uses_subfiles_v1(stripped):
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    "because the option v1 of the subfiles package is not supported."
                )

            # Handle result
            if sub_path_tex is not None:
                inp_paths.append(sub_path_tex)
                if not sub_path_tex.is_file():
                    error = f"Could not locate the input file {str(sub_path_tex)!r} {location}."
            if error is not None:
                break
            if sub_path_tex is not None:
                # A subfile is read in a group, and \include starts and ends with a new page.
                if is_subfile:
                    fh_out.write("\\begingroup\n")
                if is_include:
                    fh_out.write("\\clearpage\n")
                error, sub_inp_paths = flatten_latex(
                    sub_path_tex,
                    fh_out,
                    out_root,
                    new_root,
                    in_include=in_include or is_include,
                    subfile=is_subfile,
                )
                inp_paths.extend(sub_inp_paths)
                if error is not None:
                    break
                if is_include:
                    fh_out.write("\\clearpage\n")
                if is_subfile:
                    fh_out.write("\\endgroup\n")
            else:
                fh_out.write(rewrite_line(line, tex_root, out_root))
    if error is None and part != "end" and subfile:
        missing = {
            "class": r"\documentclass",
            "preamble": r"\begin{document}",
            "body": r"\end{document}",
        }[part]
        error = f"Could not flatten {str(path_tex)!r}, because it has no {missing}."
    return error, inp_paths


RE_USEPACKAGE = re.compile(r"\\usepackage\[(?P<options>[^]]*)]\{(?P<packages>[^}]*)}")


def uses_subfiles_v1(stripped: str) -> bool:
    r"""Test whether a line loads the `subfiles` package with the option `v1`.

    Parameters
    ----------
    stripped
        A line of LaTeX source code without comments and whitespace.

    Returns
    -------
    v1
        `True` when the line contains `\usepackage` with the option `v1` and the package `subfiles`.
    """
    return any(
        "v1" in match.group("options").split(",")
        and "subfiles" in match.group("packages").split(",")
        for match in RE_USEPACKAGE.finditer(stripped)
    )


# A path in `\subfix` is rewritten on its own, also inside one of the other commands,
# which then leave it alone, so that it is not rewritten twice.
# Braces in a path, e.g. `{fig.v2}.pdf`, are kept.
RE_REWRITE = re.compile(
    r"(?P<comopt>\\(?:includegraphics|thebibliography|verbatiminput)"
    r"(?:\s*\[.*?])?\s*)\{(?P<path>(?:(?!\\subfix)[^{}]|\{[^{}]*})*)}"
    r"|\\subfix\s*\{(?P<subfix>[^{}]*)}"
)


def rewrite_line(line: str, tex_root: Path, out_root: str) -> str:
    r"""Rewrite the path in a source line.

    Parameters
    ----------
    line
        A line of LaTeX source code, possibly containing `\includegraphics`,
        `\thebibliography`, `\verbatiminput` or `\subfix` commands that need fixing.
        The `\subfix` command of the `subfiles` package is replaced by the path it fixes.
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
        is_subfix = m.group("subfix") is not None
        old_path = Path(m.group("subfix") if is_subfix else m.group("path"))
        # An absolute path does not depend on the location of the file that contains it,
        # and on Windows, it may lie on a drive from which no relative path to `out_root` exists.
        if old_path.isabs():
            return m.group(0)
        new_path = (tex_root / old_path).relpath(out_root).normpath()
        if is_subfix:
            return str(new_path)
        # Concatenation with a `Path` would pass the LaTeX command through the `Path` constructor,
        # which replaces its backslash on Windows.
        return f"{m.group('comopt')}{{{new_path}}}"

    return RE_REWRITE.sub(repl, line)


if __name__ == "__main__":
    sys.exit(main())
