# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Flatten a LaTeX source by substituting the files it includes.

The files included with `\input`, `\include` and the commands of the `import` and `subfiles`
packages are flattened recursively.
The included files, and the directories with respect to which paths in them are interpreted,
are described in
[Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
The command `\include{file.tex}` is replaced by the flattened file
between two `\clearpage` commands,
which gives the same document as LaTeX when all files are included.
The same holds for `\includefrom`, `\subincludefrom` and `\subfileinclude`.
Because a flattened file has no separate `.aux` file for each included file,
`\includeonly` cannot be flattened and is an error,
and the hooks `include/before`, `include/end` and `include/after` are not executed.
As in LaTeX, one of these four commands in a file included with one of them is an error.
Files that include each other cannot be flattened, also when a conditional ends the cycle.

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
In the main file, `\endinput` is copied, because it has the same effect in the flattened file.

Comments, verbatim environments, `\verb`, the `comment` environment
and everything after `\end{document}` or after the line with `\endinput` in the main file
are copied unchanged, but the code in `\iffalse` is not, see
[Code Skipped in LaTeX Sources][stepup.report.api--code-skipped-in-latex-sources].

The paths in the following commands are rewritten
to be consistent with the location of the flattened output:

- `\includegraphics`, also with a star, an overlay of beamer or two optional arguments
- `\includepdf` of the `pdfpages` package
- `\bibliography`, for each of the comma-separated files
- `\verbatiminput` of the `verbatim` package
- `\lstinputlisting` of the `listings` package
- `\VerbatimInput`, `\BVerbatimInput` and `\LVerbatimInput` of the `fancyvrb` package,
  also with a star
- `\inputminted` of the `minted` package

This script is intentionally somewhat limited.
It expects that each command that includes a file is the only one present on its line,
apart from a comment, to avoid ambiguities.
If this is not the case, the script will fail.
The script also assumes that each of the commands above is contained within a single line.
"""

import argparse
import io
import re
import sys
import tempfile
from collections.abc import Sequence
from typing import TextIO

import attrs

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
    LatexLexer,
    LatexMacroError,
    find_latex_inclusion,
    scan_latex_document,
)
from .output_files import prepare_output, report_write_error
from .text_files import read_text_utf8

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
        prepare_output(args.path_out)
        with report_write_error(args.path_out):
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

    Raises
    ------
    ReportedError
        When a LaTeX source is not valid UTF-8.
    """
    path_tex = Path(path_tex)
    scan = scan_latex_document(path_tex)
    document = _FlattenDocument(fh_out, out_root, scan.bib_root, scan.environments)
    context = _FlattenContext(path_tex.parent.normpath())
    error, inp_paths, _ = _flatten_latex_source(path_tex, document, context)
    return error, inp_paths


@attrs.frozen
class _FlattenDocument:
    """The state of a flattening that is the same for all LaTeX sources of the document."""

    fh_out: TextIO = attrs.field()
    """The file object to write the flattened file to."""

    out_root: str = attrs.field()
    """The directory of the output file, needed to fix relative paths."""

    bib_root: Path | None = attrs.field()
    r"""The directory with respect to which the files of `\bibliography` must be interpreted.

    When `None`, they are interpreted with respect to the `tex_root` of the source,
    see `LatexDocument`.
    """

    environments: frozenset[str] = attrs.field()
    """The names of the skipped environments, see `LatexLexer`."""


@attrs.frozen
class _FlattenContext:
    """The state of a flattening that depends on where a LaTeX source is included."""

    tex_root: Path = attrs.field()
    """The directory with respect to which paths in the source must be interpreted."""

    included: bool = attrs.field(default=False)
    r"""When `True`, the source is included in another file, so it ends at `\endinput`."""

    in_include: bool = attrs.field(default=False)
    r"""When `True`, the source is read by a command with the rules of `\include`.

    This holds directly or through `\input`, so another such command in it is an error.
    """

    subfile: bool = attrs.field(default=False)
    r"""When `True`, the source is included with `\subfile` or `\subfileinclude`.

    Only the lines between `\begin{document}` and `\end{document}` are written.
    """

    in_subfile: bool = attrs.field(default=False)
    r"""When `True`, the source is included by a subfile, directly or through other files.

    An `\end{document}` in it is then an error.
    """

    including: tuple[tuple[Path, Path], ...] = attrs.field(default=())
    """The files being flattened that include the source, from the main file onwards.

    Each file is paired with its `tex_root`.
    """


def _flatten_latex_source(
    path_tex: Path, document: _FlattenDocument, context: _FlattenContext
) -> tuple[str | None, list[str], bool]:
    r"""Write a flattened LaTeX source, which may be the main file or an included file.

    Parameters
    ----------
    path_tex
        The LaTeX source to be flattened.
    document
        The state that is the same for all sources of the document.
    context
        The state that depends on where `path_tex` is included.

    Returns
    -------
    error
        A message that explains why the file could not be flattened, or `None` when it could.
    inp_paths
        A list of additional inputs used, up to the one that could not be flattened.
    ended
        `True` when the document ends at an `\end{document}` in `path_tex`
        or in a file it includes, or at `\endinput` in the main file,
        after which the lines are copied unchanged.
        The `\end{document}` of a subfile only ends the subfile.
    """
    inp_paths = []
    error = None
    ended = False
    chain = (*context.including, (path_tex, context.tex_root))
    lexer = LatexLexer(document.environments)
    # The part of a subfile being read: "class" before `\documentclass`,
    # "preamble" up to `\begin{document}`, "body" up to `\end{document}`, and "end" after it.
    # Lines of other files are in the "body", up to `\endinput` in an included file.
    part = "class" if context.subfile else "body"
    with io.StringIO(read_text_utf8(path_tex)) as fh:
        for iline, line in enumerate(fh):
            line = line.removesuffix("\n")
            if part == "end":
                continue
            if ended:
                document.fh_out.write(line + "\n")
                continue
            # Reduce the live code to standard form.
            # The whitespace inside the code is only kept for the inclusion commands,
            # because it may be part of a file name.
            spans = lexer.live_spans(line)
            code = " ".join(line[start:stop] for start, stop in spans).strip()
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
            if context.subfile and lexer.ended:
                # The code after `\end{document}` on the same line is not allowed.
                rest = line[spans[-1][1] :]
                rest_code = "".join(
                    rest[a:b] for a, b in LatexLexer(document.environments).live_spans(rest)
                )
                stripped += rest_code.replace(" ", "").replace("\t", "")
                if stripped != r"\end{document}":
                    error = f"Could not parse '{stripped}' {location}."
                    break
                part = "end"
                continue
            if context.in_subfile and lexer.ended:
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    r"because the subfiles package may let \end{document} end only this file."
                )
                break

            # Try to find an inclusion command
            inclusion = None
            try:
                inclusion = find_latex_inclusion(code, context.tex_root)
            except LatexMacroError:
                error = (
                    f"Could not flatten '{stripped}' {location}, "
                    "because the file name contains a macro or a macro parameter."
                )
            except ValueError:
                error = f"Could not parse '{stripped}' {location}."
            if inclusion is not None:
                if len(spans) > 1:
                    # The line also contains `\verb`, which would be lost.
                    error = f"Could not parse '{stripped}' {location}."
                elif inclusion.include and context.in_include:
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
                    elif (inclusion.path, inclusion.root) in chain:
                        cycle = chain[chain.index((inclusion.path, inclusion.root)) :]
                        names = ", ".join(repr(str(path)) for path, _ in cycle)
                        error = (
                            f"Could not flatten '{stripped}' {location}, "
                            f"because the included files form a cycle: "
                            f"{names}, {str(inclusion.path)!r}."
                        )
            elif error is None:
                reason = find_unsupported(stripped)
                if reason is not None:
                    error = f"Could not flatten '{stripped}' {location}, because {reason}."

            # Handle result
            if error is not None:
                break
            ended = lexer.ended
            if inclusion is not None:
                # A subfile is read in a group, and \include starts and ends with a new page.
                if inclusion.subfile:
                    document.fh_out.write("\\begingroup\n")
                if inclusion.include:
                    document.fh_out.write("\\clearpage\n")
                sub_context = _FlattenContext(
                    inclusion.root,
                    included=True,
                    in_include=context.in_include or inclusion.include,
                    subfile=inclusion.subfile,
                    in_subfile=context.in_subfile or context.subfile,
                    including=chain,
                )
                error, sub_inp_paths, ended = _flatten_latex_source(
                    inclusion.path, document, sub_context
                )
                inp_paths.extend(sub_inp_paths)
                if error is not None:
                    break
                if inclusion.include:
                    document.fh_out.write("\\clearpage\n")
                if inclusion.subfile:
                    document.fh_out.write("\\endgroup\n")
            else:
                segments = split_live_code(line, spans)
                if lexer.end_input is not None:
                    if context.included:
                        segments = remove_endinput(segments, lexer.end_input)
                        part = "end"
                    else:
                        # LaTeX stops reading the document after this line.
                        ended = True
                if segments is not None:
                    # TeX ends every line of a file, also the last one,
                    # so the next text written must start on a new line.
                    fixed_line = "".join(
                        rewrite_line(text, context.tex_root, document.out_root, document.bib_root)
                        if live
                        else text
                        for text, live in segments
                    )
                    document.fh_out.write(fixed_line + "\n")
    if error is None and part != "end" and context.subfile and not ended:
        missing = {
            "class": r"\documentclass",
            "preamble": r"\begin{document}",
            "body": r"\end{document}",
        }[part]
        error = f"Could not flatten {str(path_tex)!r}, because it has no {missing}."
    return error, inp_paths, ended


def split_live_code(line: str, spans: list[tuple[int, int]]) -> list[tuple[str, bool]]:
    """Split a line into the parts that are live code and the parts that are not.

    Parameters
    ----------
    line
        A line of LaTeX source code, without its newline.
    spans
        The start and end of each part of the line that is live code, see `LatexLexer`.

    Returns
    -------
    segments
        The parts of the line, in order, each with `True` when it is live code.
    """
    segments = []
    pos = 0
    for start, stop in spans:
        segments.append((line[pos:start], False))
        segments.append((line[start:stop], True))
        pos = stop
    segments.append((line[pos:], False))
    return segments


def remove_endinput(
    segments: list[tuple[str, bool]], position: int
) -> list[tuple[str, bool]] | None:
    r"""Remove `\endinput` from the live code of a line, as LaTeX reads the line.

    LaTeX still reads the rest of the line with `\endinput`,
    except for the spaces and the end of the line after it, as after any control word.

    Parameters
    ----------
    segments
        The parts of the line, see `split_live_code()`.
    position
        The position of `\endinput` in the line, see `LatexLexer.end_input`.

    Returns
    -------
    segments
        The parts of the line without `\endinput`,
        or `None` when the line is left blank, which must be dropped,
        because a blank line would end the paragraph.
    """
    offset = 0
    for i, (text, live) in enumerate(segments):
        if live and offset <= position < offset + len(text):
            start = position - offset
            stop = RE_ENDINPUT.match(text, start).end()
            before = [*segments[:i], (text[:start], True)]
            after = [(text[stop:], True), *segments[i + 1 :]]
            if "".join(chunk for chunk, _ in after).strip() != "":
                return before + after
            if "".join(chunk for chunk, _ in before).strip() != "":
                return [*before, ("%", False)]
            return None
        offset += len(text)
    raise ValueError(f"No \\endinput at position {position} of the live code.")


RE_ENDINPUT = re.compile(r"\\endinput[ \t]*")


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
# The optional arguments are those of the scan in `latex_deps`, see `RE_INCLUDEGRAPHICS`.
RE_REWRITE = re.compile(
    r"(?P<comopt>\\(?:(?P<command>includegraphics|includepdf|bibliography|verbatiminput"
    r"|lstinputlisting|[BL]?VerbatimInput)(?![a-zA-Z@])"
    r"\s*\*?\s*(?:<[^>]*>\s*)?(?:\[[^]]*]\s*){0,2}"
    r"|inputminted(?![a-zA-Z@])\s*(?:\[[^]]*]\s*)?\{[^{}]*}\s*))"
    r"\{(?P<path>(?:(?!\\subfix)[^{}]|\{[^{}]*})*)}"
    r"|\\subfix\s*\{(?P<subfix>[^{}]*)}"
)


def rewrite_line(line: str, tex_root: Path, out_root: str, bib_root: Path | None = None) -> str:
    r"""Rewrite the path in a source line.

    Parameters
    ----------
    line
        A line of LaTeX source code, possibly containing commands with a path that needs fixing,
        listed in the module docstring, or `\subfix`.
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
