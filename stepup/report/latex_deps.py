# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of dependencies from LaTeX sources."""

import re

from stepup.core.api import amend
from stepup.core.extapi import filter_dependencies
from stepup.core.path import Path, lower_extension

__all__ = ("scan_latex_deps", "strip_latex_comment")

RE_OPTIONS = re.MULTILINE | re.DOTALL
RE_INPUT = re.compile(r"\\input\s*\{([^}]*)}", RE_OPTIONS)
RE_INCLUDE = re.compile(r"\\include\s*\{([^}]*)}", RE_OPTIONS)
RE_VERBATIMINPUT = re.compile(r"\\verbatiminput\s*\{([^}]*)}", RE_OPTIONS)
RE_INCLUDEGRAPHICS = re.compile(r"\\includegraphics(?:\s*\[[^]]*])?\s*\{([^}]*)}", RE_OPTIONS)
RE_BIBLIOGRAPHY = re.compile(r"\\bibliography\s*\{([^}]*)}", RE_OPTIONS)
RE_IMPORT = re.compile(r"\\import\s*\{([^}]*)}\s*\{([^}]*)}", RE_OPTIONS)
RE_INCLUDPDF = re.compile(r"\\includepdf(?:\s*\[[^]]*])?\s*\{([^}]*)}", RE_OPTIONS)
RE_SUBFILE = re.compile(r"\\subfile(include)?\s*\{([^}]*)}", RE_OPTIONS)
RE_SUBFILES_CLASS = re.compile(r"\\documentclass\s*\[([^]]*)]\s*\{\s*subfiles\s*}", RE_OPTIONS)
RE_DOCUMENTCLASS = re.compile(r"\\documentclass(?![a-zA-Z@])")
RE_BEGIN_DOCUMENT = re.compile(r"\\begin\s*\{document}")
RE_END_DOCUMENT = re.compile(r"\\end\s*\{document}")
RE_REPREP = re.compile(r"^%REPREP (inp|out|vol) (.*)$", re.MULTILINE)
# A percent sign preceded by an even number of backslashes, i.e. not escaped.
RE_COMMENT = re.compile(r"(?<!\\)(?:\\\\)*%")


def strip_latex_comment(line: str) -> str:
    r"""Remove the comment from a line of LaTeX source code.

    A comment starts at the first percent sign that is not escaped.
    An escaped percent sign `\%` is a literal percent sign,
    while `\\%` is a line break followed by a comment.
    Comments inside verbatim material, e.g. `\verb|%|`, are not recognized.

    Parameters
    ----------
    line
        A single line of LaTeX source code, with or without a trailing newline.

    Returns
    -------
    code
        The line up to the start of the comment,
        or the unchanged line (including its newline) when it contains no comment.
    """
    match = RE_COMMENT.search(line)
    return line if match is None else line[: match.end() - 1]


def cleanup_path(path, ext=None):
    """Clean up a path of a dependency extracted from a LaTeX source.

    Parameters
    ----------
    path
        The path derived from the LaTeX source.
    ext
        The extension to be added

    Returns
    -------
    path_clean
        A cleaned up file name, including the path of the dirname.
    """
    path = path.replace("{", "")
    path = path.replace("}", "")
    path = re.sub(r"\s+", " ", path)
    path = Path(path.strip())
    if "." not in path.basename() and ext is not None:
        path = path.with_suffix(ext)
    return path.normpath()


def iter_latex_references(tex_no_comments):
    r"""Loop over file references in a TeX source without comments.

    Parameters
    ----------
    tex_no_comments
        The contents of a TeX source files from which comments were stripped.

    Yields
    ------
    relative_path
        The change in current directory implied by a TeX command.
        (This is only relevant for \import, no change in directory otherwise.)
    filename
        The filename of the file included, may include directory.
    ext
        The extension one may add if not given.
        (Approximate guess,
        because the correct extension for figures depends on details of the LaTeX compiler.)
    """
    for fn_inc in re.findall(RE_INPUT, tex_no_comments):
        yield ".", fn_inc, ".tex"
    for fn_inc in re.findall(RE_INCLUDE, tex_no_comments):
        # Unlike \input, \include appends `.tex` even when the name contains a dot.
        fn_inc = fn_inc.strip()
        yield ".", fn_inc if fn_inc.endswith(".tex") else f"{fn_inc}.tex", ".tex"
    for fn_inc in re.findall(RE_VERBATIMINPUT, tex_no_comments):
        yield ".", fn_inc, ".txt"
    for fn_inc in re.findall(RE_INCLUDEGRAPHICS, tex_no_comments):
        yield ".", fn_inc, ".pdf"
    for fn_incs in re.findall(RE_BIBLIOGRAPHY, tex_no_comments):
        for fn_inc in fn_incs.split(","):
            if fn_inc.strip():
                yield ".", fn_inc, ".bib"
    for new_root, fn_inc in re.findall(RE_IMPORT, tex_no_comments):
        yield new_root, fn_inc, ".tex"
    for fn_inc in re.findall(RE_INCLUDPDF, tex_no_comments):
        yield ".", fn_inc, ".pdf"


def iter_latex_subfiles(tex_no_comments):
    r"""Loop over the files included with `\subfile` or `\subfileinclude`.

    These commands come from the `subfiles` package.

    Parameters
    ----------
    tex_no_comments
        The contents of a TeX source file from which comments were stripped.

    Yields
    ------
    relative_path
        The directory of the subfile, with respect to which paths in the subfile are interpreted,
        as with `\subimport`.
    filename
        The filename of the subfile in that directory, including the extension `.tex`.
    """
    for include, name in re.findall(RE_SUBFILE, tex_no_comments):
        subdir, _, fn_inc = name.strip().rpartition("/")
        if include:
            # As with \include, `.tex` is appended even when the name contains a dot.
            fn_inc = fn_inc if fn_inc.endswith(".tex") else f"{fn_inc}.tex"
        yield subdir or ".", cleanup_path(fn_inc, ".tex")


def select_latex_part(tex: str, part: str) -> str:
    r"""Select the part of a TeX source that LaTeX reads in a given context.

    Parameters
    ----------
    tex
        The contents of a TeX source file from which comments were stripped,
        except for lines with `%REPREP` markers, which are then selected in the same way.
    part
        One of the following:

        - `"all"`: the complete source.
        - `"body"`: what remains of a subfile included with `\subfile` in the main document.
          Everything from `\documentclass` up to and including `\begin{document}` is left out,
          and so is everything from `\end{document}` onwards.
          A source without `\documentclass` is read completely.
        - `"preamble"`: the preamble of the main document,
          which a subfile compiled on its own loads, i.e. everything before `\begin{document}`.

    Returns
    -------
    selection
        The part of the source that LaTeX reads.
    """
    if part == "body":
        match_class = RE_DOCUMENTCLASS.search(tex)
        if match_class is None:
            return tex
        match_begin = RE_BEGIN_DOCUMENT.search(tex, match_class.end())
        if match_begin is None:
            return tex[: match_class.start()]
        match_end = RE_END_DOCUMENT.search(tex, match_begin.end())
        stop = len(tex) if match_end is None else match_end.start()
        # The newline keeps the code before and after the preamble apart.
        return tex[: match_class.start()] + "\n" + tex[match_begin.end() : stop]
    if part == "preamble":
        match_begin = RE_BEGIN_DOCUMENT.search(tex)
        return tex if match_begin is None else tex[: match_begin.start()]
    if part == "all":
        return tex
    raise ValueError(f"Unknown part of a LaTeX source: {part!r}")


def scan_latex_deps(path_tex, tex_root=None, do_amend=True):
    r"""Scan LaTeX source code for dependencies.

    The files included with `\input`, `\include`, `\import` and the commands
    `\subfile` and `\subfileinclude` of the `subfiles` package are scanned recursively.
    As in LaTeX, only the body of a file included with `\subfile` is scanned,
    and paths in it are relative to its own directory.
    A subfile compiled on its own, i.e. one with the class `subfiles`,
    also depends on the main file and on the files referenced in the preamble of the main file.

    Parameters
    ----------
    path_tex
        The path to the LaTeX source to scan.
    tex_root
        The directory with respect to which the latex file references should be interpreted.
    do_amend
        When True, all opened TeX files are amended as input to the current step.

    Returns
    -------
    inp
        Files read by the LaTeX source, excluding BibTeX databases.
    bib
        BibTeX databases referenced by the LaTeX source.
    out
        Files declared with a `%REPREP out` comment in the LaTeX source.
    vol
        Files declared with a `%REPREP vol` comment in the LaTeX source.
    """
    deps = {"inp": set(), "bib": set(), "out": set(), "vol": set()}
    _scan_latex_source(Path(path_tex), None if tex_root is None else Path(tex_root), "all", deps)

    # Filter dependencies to exclude global files
    inp = filter_dependencies(deps["inp"])
    bib = filter_dependencies(deps["bib"])
    if do_amend:
        amend(inp=[path for path in inp if lower_extension(path) == ".tex"])

    return sorted(inp), sorted(bib), sorted(deps["out"]), sorted(deps["vol"])


def _scan_latex_source(path_tex: Path, tex_root: Path | None, part: str, deps: dict[str, set]):
    r"""Add the dependencies of a LaTeX source, and of the sources it includes, to `deps`.

    Parameters
    ----------
    path_tex
        The path to the LaTeX source to scan. Nothing is added when it does not exist.
    tex_root
        The directory with respect to which the latex file references should be interpreted.
        When `None`, the directory of `path_tex` is used.
    part
        The part of the source that LaTeX reads, see `select_latex_part()`.
    deps
        A dictionary with the sets `inp`, `bib`, `out` and `vol`, see `scan_latex_deps()`,
        to which the dependencies are added.
    """
    if not path_tex.is_file():
        return
    tex_root = path_tex.parent.normpath() if tex_root is None else tex_root
    with open(path_tex, encoding="utf-8") as fh:
        stripped = []
        for line in fh:
            if "%REPREP ignore" in line:
                continue
            if RE_REPREP.match(line):
                # Kept in place, so that the selection of the part also applies to the markers.
                stripped.append(line.rstrip())
            else:
                line = strip_latex_comment(line).rstrip()
                if len(line) > 0:
                    stripped.append(line)
    selection = select_latex_part("\n".join(stripped), part)

    for kind, path in RE_REPREP.findall(selection):
        deps[kind].add((tex_root / path.strip()).normpath())
    tex_no_comments = RE_REPREP.sub("", selection)

    # Process the file references
    for new_root, fn_inc, ext in iter_latex_references(tex_no_comments):
        new_root = (tex_root / cleanup_path(new_root)).normpath()
        path_inc = (new_root / cleanup_path(fn_inc, ext)).normpath()
        deps["bib" if ext == ".bib" else "inp"].add(path_inc)
        if ext == ".tex":
            _scan_latex_source(path_inc, new_root, "all", deps)
    for subdir, fn_inc in iter_latex_subfiles(tex_no_comments):
        new_root = (tex_root / cleanup_path(subdir)).normpath()
        path_inc = (new_root / fn_inc).normpath()
        deps["inp"].add(path_inc)
        _scan_latex_source(path_inc, new_root, "body", deps)

    # A subfile compiled on its own loads the preamble of the main file.
    # Only the preamble is scanned, because the main file includes the subfile.
    # LaTeX looks for the files in that preamble in the working directory before
    # the directory of the main file, but only the latter is consistent with the main document.
    if part == "all":
        match = RE_SUBFILES_CLASS.search(select_latex_part(tex_no_comments, "preamble"))
        if match is not None:
            path_main = (tex_root / cleanup_path(match.group(1), ".tex")).normpath()
            deps["inp"].add(path_main)
            _scan_latex_source(path_main, path_main.parent.normpath(), "preamble", deps)
