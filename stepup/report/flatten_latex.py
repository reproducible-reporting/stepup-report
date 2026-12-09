# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Flatten a LaTeX source by substituting the files it includes.

The files included with `\input`, `\include` and the commands of the `import` and `subfiles`
packages are flattened recursively.
The included files, and the directories with respect to which paths in them are interpreted,
are described in
[Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
The command `\include{file}` is replaced by the flattened file between two `\clearpage` commands,
which gives the same document as LaTeX when all files are included.
The same holds for `\includefrom`, `\subincludefrom` and `\subfileinclude`.
Because a flattened file has no separate `.aux` file for each included file,
`\includeonly` cannot be flattened and is an error,
and the hooks `include/before`, `include/end` and `include/after` are not executed.
As in LaTeX, one of these four commands in a file included with one of them is an error.

The commands `\subfile` and `\subfileinclude` of the `subfiles` package
are replaced by the body of the subfile between `\begingroup` and `\endgroup`,
which is what LaTeX reads in the main document.
`\subfix{path}` is replaced by the rewritten path.
A subfile must contain `\documentclass`, `\begin{document}` and `\end{document}`,
each on a line of its own, with only comments before `\documentclass`.
The option `v1` of the `subfiles` package is not supported,
and a file with the class `subfiles` cannot be flattened on its own.

As in LaTeX, an included file ends at the line with `\endinput`,
of which the rest is still copied, without `\endinput`.
Only a bare `\endinput` is supported, not one inside a conditional,
e.g. `\ifdefined\x\endinput\fi`, which ends the file as if LaTeX always executed it,
because conditionals cannot be evaluated without running LaTeX.
In the main file, `\endinput` is copied, because it has the same effect in the flattened file.

The following commands are rewritten to be consistent with the location of the flattened output:

- `\includegraphics`
- `\bibliography`, for each of the comma-separated files
- `\verbatiminput`

This script is intentionally somewhat limited.
It expects that each command that includes a file is the only one present on its line,
to avoid ambiguities.
If this is not the case, the script will fail.
The script also assumes the `\includegraphics`, `\bibliography` and `\verbatiminput`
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
from .latex_deps import (
    LatexMacroError,
    find_latex_bib_root,
    find_latex_inclusion,
    strip_latex_comment,
)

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
        r"by substituting the files included with \input, \include "
        "and the commands of the import and subfiles packages.",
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
        r"including the files included with \input, \include "
        "and the commands of the import and subfiles packages, "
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


def flatten_latex(path_tex: str, fh_out: TextIO, out_root: str) -> tuple[str | None, list[str]]:
    r"""Write a flattened LaTeX file.

    Parameters
    ----------
    path_tex
        The main LaTeX source to be flattened.
    fh_out
        The file object to write the flattened file to.
    out_root
        The directory of the output file, needed to fix relative paths.

    Returns
    -------
    error
        A message that explains why the file could not be flattened, or `None` when it could.
    inp_paths
        A list of additional inputs used, up to the one that could not be flattened.
    """
    path_tex = Path(path_tex)
    return _flatten_latex_source(
        path_tex, fh_out, out_root, path_tex.parent.normpath(), find_latex_bib_root(path_tex)
    )


def _flatten_latex_source(
    path_tex: Path,
    fh_out: TextIO,
    out_root: str,
    tex_root: Path,
    bib_root: Path | None,
    *,
    included: bool = False,
    in_include: bool = False,
    subfile: bool = False,
) -> tuple[str | None, list[str]]:
    r"""Write a flattened LaTeX source, which may be the main file or an included file.

    Parameters
    ----------
    path_tex
        The LaTeX source to be flattened.
    fh_out
        The file object to write the flattened file to.
    out_root
        The directory of the output file, needed to fix relative paths.
    tex_root
        The directory with respect to which paths in the LaTeX source must be interpreted.
    bib_root
        The directory with respect to which the files of `\bibliography` must be interpreted,
        or `None` when they follow `tex_root`, see `find_latex_bib_root()`.
    included
        When `True`, `path_tex` is included in another file, so it ends at `\endinput`.
    in_include
        When `True`, `path_tex` is read by a command with the rules of `\include`,
        directly or through `\input`, so another such command in it is an error.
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
    error = None
    # The part of a subfile being read: "class" before `\documentclass`,
    # "preamble" up to `\begin{document}`, "body" up to `\end{document}`, and "end" after it.
    # Lines of other files are in the "body", up to `\endinput` in an included file.
    part = "class" if subfile else "body"
    with open(path_tex, encoding="utf-8") as fh:
        for iline, line in enumerate(fh):
            # Reduce line to standard form.
            # The whitespace inside the line is only kept for the inclusion commands,
            # because it may be part of a file name.
            code = strip_latex_comment(line).strip()
            stripped = code.replace(" ", "").replace("\t", "")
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

            # Try to find an inclusion command
            inclusion = None
            try:
                inclusion = find_latex_inclusion(code, tex_root)
            except LatexMacroError:
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    "because the file name contains a macro or a macro parameter."
                )
            except ValueError:
                error = f"Could not parse '{stripped}' {location}."
            if inclusion is not None:
                if inclusion.include and in_include:
                    error = (
                        f"Could not flatten '{stripped}' {location}, "
                        r"because \include cannot be nested."
                    )
                else:
                    inp_paths.append(inclusion.path)
                    if not inclusion.path.is_file():
                        error = (
                            f"Could not locate the input file {str(inclusion.path)!r} {location}."
                        )
            elif error is None:
                reason = find_unsupported(stripped)
                if reason is not None:
                    error = f"Could not flatten '{stripped}' {location}, because {reason}."

            # Handle result
            if error is not None:
                break
            if inclusion is not None:
                # A subfile is read in a group, and \include starts and ends with a new page.
                if inclusion.subfile:
                    fh_out.write("\\begingroup\n")
                if inclusion.include:
                    fh_out.write("\\clearpage\n")
                error, sub_inp_paths = _flatten_latex_source(
                    inclusion.path,
                    fh_out,
                    out_root,
                    inclusion.root,
                    bib_root,
                    included=True,
                    in_include=in_include or inclusion.include,
                    subfile=inclusion.subfile,
                )
                inp_paths.extend(sub_inp_paths)
                if error is not None:
                    break
                if inclusion.include:
                    fh_out.write("\\clearpage\n")
                if inclusion.subfile:
                    fh_out.write("\\endgroup\n")
            else:
                # LaTeX still reads the rest of the line with `\endinput`,
                # except for the spaces and the end of the line after it, as after any control word.
                # A line left blank is dropped, because it would end the paragraph.
                match = RE_ENDINPUT.search(strip_latex_comment(line)) if included else None
                if match is not None:
                    before, after = line[: match.start()], line[match.end() :]
                    if after.strip() != "":
                        line = before + after
                    elif before.strip() != "":
                        line = before + "%"
                    else:
                        line = ""
                    part = "end"
                if line != "":
                    # TeX ends every line of a file, also the last one,
                    # so the next text written must start on a new line.
                    fixed_line = rewrite_line(line.removesuffix("\n"), tex_root, out_root, bib_root)
                    fh_out.write(fixed_line + "\n")
    if error is None and part != "end" and subfile:
        missing = {
            "class": r"\documentclass",
            "preamble": r"\begin{document}",
            "body": r"\end{document}",
        }[part]
        error = f"Could not flatten {str(path_tex)!r}, because it has no {missing}."
    return error, inp_paths


RE_ENDINPUT = re.compile(r"\\endinput(?![a-zA-Z@])[ \t]*")


def find_unsupported(stripped: str) -> str | None:
    """Find out whether a line without an inclusion command cannot be flattened.

    Parameters
    ----------
    stripped
        A line of LaTeX source code without comments and whitespace.

    Returns
    -------
    reason
        Why the line cannot be flattened, or `None` when it can.
    """
    if r"\includeonly{" in stripped:
        return r"a flattened file contains every file included with \include"
    if stripped.startswith(r"\documentclass") and stripped.endswith("{subfiles}"):
        return "a subfile cannot be flattened on its own. Flatten its main file instead"
    if uses_subfiles_v1(stripped):
        return "the option v1 of the subfiles package is not supported"
    return None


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
    r"(?P<comopt>\\(?P<command>includegraphics|bibliography|verbatiminput)(?![a-zA-Z@])"
    r"(?:\s*\[.*?])?\s*)\{(?P<path>(?:(?!\\subfix)[^{}]|\{[^{}]*})*)}"
    r"|\\subfix\s*\{(?P<subfix>[^{}]*)}"
)


def rewrite_line(line: str, tex_root: Path, out_root: str, bib_root: Path | None = None) -> str:
    r"""Rewrite the path in a source line.

    Parameters
    ----------
    line
        A line of LaTeX source code, possibly containing `\includegraphics`,
        `\bibliography`, `\verbatiminput` or `\subfix` commands that need fixing.
        The `\subfix` command of the `subfiles` package is replaced by the path it fixes.
    tex_root
        The directory with respect to which paths in the LaTeX source should be interpreted.
    out_root
        The new directory,
        with respect to which paths in the rewritten LaTeX source must be interpreted.
    bib_root
        The directory with respect to which the files of `\bibliography` should be interpreted,
        or `None` when they follow `tex_root`.

    Returns
    -------
    fixed_line
        A line in which the paths are fixed.
    """

    def fix(path: str, root: Path = tex_root) -> Path:
        return (root / path).relpath(out_root).normpath()

    def repl(m):
        if m.group("command") == "bibliography":
            # Several files may be listed, each of which is relative to the same location.
            root = tex_root if bib_root is None else bib_root
            items = [
                item if item == "" or Path(item).isabs() else str(fix(item, root))
                for item in (item.strip() for item in m.group("path").split(","))
            ]
            return f"{m.group('comopt')}{{{','.join(items)}}}"
        is_subfix = m.group("subfix") is not None
        old_path = Path(m.group("subfix") if is_subfix else m.group("path"))
        # An absolute path does not depend on the location of the file that contains it,
        # and on Windows, it may lie on a drive from which no relative path to `out_root` exists.
        if old_path.isabs():
            return m.group(0)
        new_path = fix(old_path)
        if is_subfix:
            return str(new_path)
        # Concatenation with a `Path` would pass the LaTeX command through the `Path` constructor,
        # which replaces its backslash on Windows.
        return f"{m.group('comopt')}{{{new_path}}}"

    return RE_REWRITE.sub(repl, line)


if __name__ == "__main__":
    sys.exit(main())
