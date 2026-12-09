# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of dependencies from LaTeX sources."""

import re
from collections.abc import Iterator

import attrs

from stepup.core.api import amend
from stepup.core.extapi import filter_dependencies
from stepup.core.path import Path, lower_extension

__all__ = (
    "LatexMacroError",
    "find_latex_bib_root",
    "find_latex_inclusion",
    "find_latex_roots",
    "scan_latex_deps",
    "strip_latex_comment",
)

RE_OPTIONS = re.MULTILINE | re.DOTALL
# Commands that read another LaTeX source, with one argument or,
# for the commands of the `import` package, an optional star and two arguments.
INCLUSION_COMMANDS_1 = r"input|include|subfile|subfileinclude"
INCLUSION_COMMANDS_2 = r"(?:sub)?(?:import|inputfrom|includefrom)"
RE_INCLUSION = re.compile(
    rf"\\(?:(?P<command>{INCLUSION_COMMANDS_1})(?![a-zA-Z@])\s*\{{(?P<name>[^}}]*)}}"
    rf"|(?P<import_command>{INCLUSION_COMMANDS_2})(?![a-zA-Z@])"
    rf"\s*\*?\s*\{{(?P<dir>[^}}]*)}}\s*\{{(?P<import_name>[^}}]*)}})",
    RE_OPTIONS,
)
# The start of an inclusion command, used to detect commands that are not alone on their line.
RE_INCLUSION_START = re.compile(
    rf"\\(?:{INCLUSION_COMMANDS_1}|{INCLUSION_COMMANDS_2})(?![a-zA-Z@])\s*\*?\s*\{{"
)
# The argument of a command that refers to a file, which may contain one level of braces,
# e.g. `{fig.v2}.png` or `\subfix{fig.png}`.
ARGUMENT = r"\{((?:[^{}]|\{[^{}]*})*)}"
RE_VERBATIMINPUT = re.compile(rf"\\verbatiminput\s*{ARGUMENT}", RE_OPTIONS)
RE_INCLUDEGRAPHICS = re.compile(rf"\\includegraphics(?:\s*\[[^]]*])?\s*{ARGUMENT}", RE_OPTIONS)
RE_BIBLIOGRAPHY = re.compile(rf"\\bibliography\s*{ARGUMENT}", RE_OPTIONS)
RE_INCLUDPDF = re.compile(rf"\\includepdf(?:\s*\[[^]]*])?\s*{ARGUMENT}", RE_OPTIONS)
RE_SUBFIX = re.compile(r"\\subfix\s*\{([^{}]*)}")
RE_PACKAGES = re.compile(
    r"\\(?:usepackage|RequirePackage)(?![a-zA-Z@])\s*(?:\[[^]]*]\s*)?\{([^}]*)}", RE_OPTIONS
)
RE_SUBFILES_CLASS = re.compile(r"\\documentclass\s*\[([^]]*)]\s*\{\s*subfiles\s*}", RE_OPTIONS)
RE_DOCUMENTCLASS = re.compile(r"\\documentclass(?![a-zA-Z@])")
RE_BEGIN_DOCUMENT = re.compile(r"\\begin\s*\{document}")
RE_END_DOCUMENT = re.compile(r"\\end\s*\{document}")
RE_REPREP = re.compile(r"^%REPREP (inp|out|vol) (.*)$", re.MULTILINE)
# A percent sign preceded by an even number of backslashes, i.e. not escaped.
RE_COMMENT = re.compile(r"(?<!\\)(?:\\\\)*%")


class LatexMacroError(ValueError):
    """A file name in a LaTeX source contains a macro or a macro parameter.

    Such a file name cannot be resolved without running TeX.
    """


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


def cleanup_path(path: str, ext: str | None = None) -> Path | None:
    r"""Clean up a path of a dependency extracted from a LaTeX source.

    As in LaTeX, quotes are removed, e.g. `"my chapters/ch"` becomes `my chapters/ch`.
    The `\subfix` command of the `subfiles` package is replaced by the path it fixes,
    because the path is already interpreted relative to the directory of the subfile.

    Parameters
    ----------
    path
        The path derived from the LaTeX source.
    ext
        The extension to be added when the file name has none.

    Returns
    -------
    path_clean
        A cleaned up file name, including the path of the dirname,
        or `None` when the path contains another macro or a macro parameter, e.g. `#1`,
        which cannot be resolved without running TeX.
        A `#` is never part of a scanned file name,
        even though LaTeX can read such a file outside a macro definition.
    """
    path = RE_SUBFIX.sub(r"\1", path)
    if "\\" in path or "#" in path:
        return None
    path = re.sub(r'[{}"]', "", path)
    path = re.sub(r"\s+", " ", path)
    path = Path(path.strip())
    if "." not in path.basename() and ext is not None:
        path = path.with_suffix(ext)
    return path.normpath()


def loads_subfiles(tex_no_comments: str) -> bool:
    r"""Test whether a LaTeX source loads the `subfiles` package.

    Parameters
    ----------
    tex_no_comments
        The contents of a TeX source file from which comments were stripped.

    Returns
    -------
    subfiles
        `True` when `\usepackage` or `\RequirePackage` lists the package `subfiles`.
    """
    return any(
        "subfiles" in (package.strip() for package in packages.split(","))
        for packages in RE_PACKAGES.findall(tex_no_comments)
    )


def iter_latex_references(tex_no_comments):
    r"""Loop over the references to files that are not LaTeX sources, e.g. figures.

    The LaTeX sources read by inclusion commands are found by `iter_latex_inclusions()`.

    Parameters
    ----------
    tex_no_comments
        The contents of a TeX source files from which comments were stripped.

    Yields
    ------
    filename
        The filename of the file referenced, may include directory.
    ext
        The extension one may add if not given.
        (Approximate guess,
        because the correct extension for figures depends on details of the LaTeX compiler.)
        For the files of `\bibliography`, it is `.bib`,
        which BibTeX appends to every name that does not end with `.bib`.
    """
    for fn_inc in re.findall(RE_VERBATIMINPUT, tex_no_comments):
        yield fn_inc, ".txt"
    for fn_inc in re.findall(RE_INCLUDEGRAPHICS, tex_no_comments):
        yield fn_inc, ".pdf"
    for fn_incs in re.findall(RE_BIBLIOGRAPHY, tex_no_comments):
        for fn_inc in fn_incs.split(","):
            if fn_inc.strip():
                yield fn_inc, ".bib"
    for fn_inc in re.findall(RE_INCLUDPDF, tex_no_comments):
        yield fn_inc, ".pdf"


@attrs.frozen
class LatexInclusion:
    r"""A LaTeX source read by an inclusion command, e.g. `\input` or `\subimport`."""

    path: Path = attrs.field()
    """The LaTeX source that is read."""

    root: Path = attrs.field()
    """The directory with respect to which relative paths in the included source are interpreted."""

    include: bool = attrs.field()
    r"""When `True`, the rules of `\include` apply.

    The source is read on a new page and may not contain another `\include`.
    """

    subfile: bool = attrs.field()
    r"""When `True`, the source is a subfile of the `subfiles` package.

    Only its body is read, between `\begingroup` and `\endgroup`.
    """


def parse_latex_inclusion(match: re.Match, tex_root: Path) -> LatexInclusion | None:
    r"""Interpret a match of `RE_INCLUSION`.

    The rules are explained in the section
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources]
    of the API documentation.

    Parameters
    ----------
    match
        A match of `RE_INCLUSION`.
    tex_root
        The directory with respect to which relative paths in the source containing the command
        are interpreted.

    Returns
    -------
    inclusion
        The source that is read and how it is read,
        or `None` when its path contains a macro or a macro parameter, see `cleanup_path()`.
    """
    command = match.group("command")
    if command is None:
        command = match.group("import_command")
        subdir = match.group("dir")
        name = match.group("import_name")
    elif command.startswith("subfile"):
        subdir, _, name = match.group("name").strip().rpartition("/")
        subdir = subdir or "."
    else:
        subdir = None
        name = match.group("name")
    name = cleanup_path(name)
    if name is None:
        return None
    if subdir is None:
        root = tex_root
    else:
        subdir = cleanup_path(subdir)
        if subdir is None:
            return None
        root = (tex_root / subdir).normpath()
    include = command.endswith(("include", "includefrom"))
    # Unlike \input, \include appends `.tex` even when the name contains a dot.
    if include and not name.endswith(".tex"):
        name = Path(f"{name}.tex")
    elif "." not in name.basename():
        name = name.with_suffix(".tex")
    path = (root / name).normpath()
    return LatexInclusion(path, root, include, command.startswith("subfile"))


def iter_latex_inclusions(tex_no_comments: str, tex_root: Path) -> Iterator[LatexInclusion]:
    r"""Loop over the LaTeX sources read by inclusion commands, e.g. `\input` or `\subimport`.

    Inclusions whose path contains a macro or a macro parameter are skipped,
    see `cleanup_path()`.

    Parameters
    ----------
    tex_no_comments
        The contents of a TeX source file from which comments were stripped.
    tex_root
        The directory with respect to which relative paths in the source are interpreted.

    Yields
    ------
    inclusion
        A source that is read and how it is read.
    """
    for match in RE_INCLUSION.finditer(tex_no_comments):
        inclusion = parse_latex_inclusion(match, tex_root)
        if inclusion is not None:
            yield inclusion


def find_latex_inclusion(code: str, tex_root: Path) -> LatexInclusion | None:
    r"""Find the inclusion command on a line of LaTeX source code that contains nothing else.

    Parameters
    ----------
    code
        A line of LaTeX source code without comments and without leading or trailing whitespace.
    tex_root
        The directory with respect to which relative paths in the source are interpreted.

    Returns
    -------
    inclusion
        The source that is read and how it is read,
        or `None` when the line contains no inclusion command.

    Raises
    ------
    LatexMacroError
        When the path of the included source contains a macro or a macro parameter,
        see `cleanup_path()`.
    ValueError
        When the line contains an inclusion command together with other code.
    """
    match = RE_INCLUSION.fullmatch(code)
    if match is not None:
        inclusion = parse_latex_inclusion(match, tex_root)
        if inclusion is None:
            raise LatexMacroError(f"The file name contains a macro or a macro parameter: {code!r}")
        return inclusion
    if RE_INCLUSION_START.search(code) is not None:
        raise ValueError(f"An inclusion command is not alone on its line: {code!r}")
    return None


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

    The files included with `\input`, `\include`, the commands of the `import` package
    and the commands `\subfile` and `\subfileinclude` of the `subfiles` package
    are scanned recursively, following the rules in
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
    As in LaTeX, only the body of a file included with `\subfile` is scanned.
    A subfile compiled on its own, i.e. one with the class `subfiles`,
    also depends on the main file and on the files referenced in the preamble of the main file.

    Parameters
    ----------
    path_tex
        The path to the LaTeX source to scan.
    tex_root
        The directory with respect to which the latex file references should be interpreted.
        When `None`, the directory of `path_tex` is used.
    do_amend
        When `True`, all opened TeX files are amended as input to the current step.

    Returns
    -------
    inp
        Files read by the LaTeX source, excluding BibTeX databases.
    bib
        BibTeX databases referenced by the LaTeX source.
        Neither `inp` nor `bib` contains the files in `out` or `vol`,
        because the compilation itself writes these files before reading them,
        e.g. with shell escape.
    out
        Files declared with a `%REPREP out` comment in the LaTeX source.
    vol
        Files declared with a `%REPREP vol` comment in the LaTeX source.
    """
    path_tex = Path(path_tex)
    tex_root = path_tex.parent.normpath() if tex_root is None else Path(tex_root)
    scan = _LatexScan()
    scan.scan_source(path_tex, tex_root, "all")
    bib_root = scan.bib_root(tex_root)
    bib = {((root if bib_root is None else bib_root) / path).normpath() for root, path in scan.bib}
    written = scan.deps["out"] | scan.deps["vol"]

    # Filter dependencies to exclude global files
    inp = filter_dependencies(scan.deps["inp"] - written)
    bib = filter_dependencies(bib - written)
    if do_amend:
        amend(inp=[path for path in inp if lower_extension(path) == ".tex"])

    return sorted(inp), sorted(bib), sorted(scan.deps["out"]), sorted(scan.deps["vol"])


def find_latex_roots(path_tex: Path) -> dict[Path, Path]:
    r"""Find the LaTeX sources read by a main file, with the root directory of each source.

    The sources are followed with the same rules as in `scan_latex_deps()`.
    Sources that do not exist are included, but not scanned.

    Parameters
    ----------
    path_tex
        The path to the main LaTeX source.

    Returns
    -------
    roots
        The root directory of each source, including the main file,
        i.e. the directory with respect to which relative paths in that source are interpreted.
        When a source is read in several ways, the root directory of the first is given.
        All paths are normalized and start like `path_tex`.
    """
    scan = _LatexScan()
    scan.scan_source(Path(path_tex).normpath(), None, "all")
    return scan.roots


def find_latex_bib_root(path_tex: Path) -> Path | None:
    r"""Find the directory with respect to which the files of `\bibliography` are interpreted.

    The rule is explained in the section
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources]
    of the API documentation.

    Parameters
    ----------
    path_tex
        The path to the main LaTeX source.

    Returns
    -------
    bib_root
        The directory of `path_tex`,
        or `None` when the document loads the `subfiles` package,
        which makes the files of `\bibliography` relative to the root directory
        of the source that contains the command.
    """
    path_tex = Path(path_tex)
    tex_root = path_tex.parent.normpath()
    scan = _LatexScan()
    scan.scan_source(path_tex, tex_root, "all")
    return scan.bib_root(tex_root)


@attrs.define
class _LatexScan:
    """The dependencies collected while LaTeX sources are scanned recursively."""

    deps: dict[str, set[Path]] = attrs.field(
        factory=lambda: {"inp": set(), "out": set(), "vol": set()}
    )
    """The sets `inp`, `out` and `vol`, see `scan_latex_deps()`."""

    roots: dict[Path, Path] = attrs.field(factory=dict)
    """The root directory of each source, see `find_latex_roots()`."""

    bib: list[tuple[Path, Path]] = attrs.field(factory=list)
    r"""The files of `\bibliography`, each with the root directory of its source.

    They are resolved after the scan, see `bib_root()`.
    """

    subfiles: bool = attrs.field(default=False)
    """When `True`, a scanned source loads or uses the `subfiles` package."""

    def bib_root(self, base: Path) -> Path | None:
        r"""Return the directory with respect to which the files of `\bibliography` are interpreted.

        Parameters
        ----------
        base
            The root directory of the main file.

        Returns
        -------
        bib_root
            `base`, or `None` when the files are relative to the root directory of their source,
            because the `subfiles` package is loaded.
        """
        return None if self.subfiles else base

    def scan_source(self, path_tex: Path, tex_root: Path | None, part: str):
        """Add the dependencies of a LaTeX source, and of the sources it includes.

        Parameters
        ----------
        path_tex
            The path to the LaTeX source to scan. Nothing is added when it does not exist.
        tex_root
            The directory with respect to which the latex file references should be interpreted.
            When `None`, the directory of `path_tex` is used.
        part
            The part of the source that LaTeX reads, see `select_latex_part()`.
        """
        tex_root = path_tex.parent.normpath() if tex_root is None else tex_root
        self.roots.setdefault(path_tex, tex_root)
        if not path_tex.is_file():
            return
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
            self.deps[kind].add((tex_root / path.strip()).normpath())
        tex_no_comments = RE_REPREP.sub("", selection)
        if loads_subfiles(tex_no_comments):
            self.subfiles = True

        # Process the file references
        for inclusion in iter_latex_inclusions(tex_no_comments, tex_root):
            self.deps["inp"].add(inclusion.path)
            if inclusion.subfile:
                self.subfiles = True
            part_inc = "body" if inclusion.subfile else "all"
            self.scan_source(inclusion.path, inclusion.root, part_inc)
        for fn_inc, ext in iter_latex_references(tex_no_comments):
            path_clean = cleanup_path(fn_inc, None if ext == ".bib" else ext)
            if path_clean is None:
                continue
            if ext == ".bib":
                # BibTeX appends `.bib` even when the name contains a dot,
                # and it does not fall back to the name without `.bib`,
                # so the file name does not depend on which files exist.
                if not path_clean.endswith(".bib"):
                    path_clean = Path(f"{path_clean}.bib")
                self.bib.append((tex_root, path_clean))
            else:
                self.deps["inp"].add((tex_root / path_clean).normpath())

        # A subfile compiled on its own loads the preamble of the main file.
        # Only the preamble is scanned, because the main file includes the subfile.
        # LaTeX looks for the files in that preamble in the working directory before
        # the directory of the main file, but only the latter is consistent with the main document.
        if part == "all":
            match = RE_SUBFILES_CLASS.search(select_latex_part(tex_no_comments, "preamble"))
            path_clean = None if match is None else cleanup_path(match.group(1), ".tex")
            if path_clean is not None:
                self.subfiles = True
                path_main = (tex_root / path_clean).normpath()
                self.deps["inp"].add(path_main)
                self.scan_source(path_main, path_main.parent.normpath(), "preamble")
