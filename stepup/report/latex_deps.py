# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of dependencies from LaTeX sources."""

import io
import re
from collections.abc import Iterator

import attrs

from stepup.core.api import amend
from stepup.core.exceptions import ReportedError
from stepup.core.extapi import filter_dependencies
from stepup.core.path import Path, StrPath, lower_extension

from .text_files import read_text_utf8

__all__ = (
    "LatexDeps",
    "LatexDocument",
    "LatexLexer",
    "LatexMacroError",
    "find_latex_inclusion",
    "find_latex_roots",
    "scan_latex_deps",
    "scan_latex_document",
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
RE_VERBATIMINPUT = re.compile(rf"\\verbatiminput(?![a-zA-Z@])\s*\*?\s*{ARGUMENT}", RE_OPTIONS)
# The star and the two optional arguments of `graphicx`, and the overlay of beamer.
RE_INCLUDEGRAPHICS = re.compile(
    rf"\\includegraphics(?![a-zA-Z@])\s*\*?\s*(?:<[^>]*>\s*)?(?:\[[^]]*]\s*){{0,2}}{ARGUMENT}",
    RE_OPTIONS,
)
# Commands of `listings`, `fancyvrb` and `minted` that read a file with its extension.
# The commands of `fancyvrb` accept a star, which shows spaces as visible symbols.
RE_LISTING = re.compile(
    r"\\(?:(?:lstinputlisting(?![a-zA-Z@])|[BL]?VerbatimInput(?![a-zA-Z@])\s*\*?)"
    r"\s*(?:\[[^]]*]\s*)?"
    rf"|inputminted(?![a-zA-Z@])\s*(?:\[[^]]*]\s*)?\{{[^{{}}]*}}\s*){ARGUMENT}",
    RE_OPTIONS,
)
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
# A line that starts with a marker, which must then be valid, see `parse_marker()`.
RE_MARKER_START = re.compile(r"[ \t]*%(?:STEPUP|REPREP)")
RE_MARKER = re.compile(r"[ \t]*%STEPUP[ \t]+(inp|out|vol)[ \t]+([^%]*[^%\s])[ \t]*")
RE_MARKER_WORD = re.compile(r"[ \t]*%STEPUP(?:[ \t]+(\S+))?")
RE_IGNORE = re.compile(r"%STEPUP[ \t]+ignore")
# Stands for the marker with the given index in the list of markers of a source,
# so that selecting the part of the source cannot be confused by the path in a marker.
# Live code never starts a line with `%`.
RE_MARKER_PLACEHOLDER = re.compile(r"^%STEPUP (\d+)$", re.MULTILINE)
# A control sequence, whose name is a word or a single character, or a percent sign.
# Matching the control sequences first ensures that `\%` is not taken for a comment.
RE_TOKEN = re.compile(r"\\(?:(?P<word>[a-zA-Z@]+)|.)|%", re.DOTALL)
RE_ENVIRONMENT_NAME = re.compile(r"[ \t]*\{([^{}]*)}")
RE_EXCLUDECOMMENT = re.compile(r"\\excludecomment\s*\{([^{}]*)}")
RE_INCLUDECOMMENT = re.compile(r"\\(?:includecomment|specialcomment)\s*\{([^{}]*)}")
# Environments whose contents LaTeX does not execute, whatever the packages that are loaded,
# because a document without the package that defines one fails on the undefined environment.
VERBATIM_ENVIRONMENTS = frozenset(
    {
        # LaTeX kernel
        "verbatim",
        "verbatim*",
        "filecontents",
        "filecontents*",
        # listings
        "lstlisting",
        # fancyvrb
        "Verbatim",
        "Verbatim*",
        "BVerbatim",
        "BVerbatim*",
        "LVerbatim",
        "LVerbatim*",
        "SaveVerbatim",
        "VerbatimOut",
        # minted
        "minted",
    }
)


class LatexMacroError(ValueError):
    """A file name in a LaTeX source contains a macro or a macro parameter.

    Such a file name cannot be resolved without running TeX.
    """


@attrs.define
class LatexLexer:
    r"""Find the live code in the lines of a LaTeX source, i.e. the code that LaTeX executes.

    The lines of one source are passed in order to `live_spans()`,
    because a skipped environment may span several lines.
    The rules are explained in the section
    [Code Skipped in LaTeX Sources][stepup.report.api--code-skipped-in-latex-sources]
    of the API documentation.
    """

    environments: frozenset[str] = attrs.field(default=VERBATIM_ENVIRONMENTS)
    """The names of the skipped environments."""

    block: str | None = attrs.field(default=None, init=False)
    """The name of the skipped environment being read, or `None` at the top level."""

    end_document: int | None = attrs.field(default=None, init=False)
    r"""The position of `\end{document}` in the line that contains it, or `None` before it."""

    end_input: int | None = attrs.field(default=None, init=False)
    r"""The position of the first `\endinput` in the last line, or `None` when it has none.

    LaTeX still reads the rest of that line, so `live_spans()` treats it as usual.
    Whether LaTeX stops reading the source after it depends on the part being read.
    """

    @property
    def ended(self) -> bool:
        r"""Whether an `\end{document}` was found, after which no code follows."""
        return self.end_document is not None

    def live_spans(self, line: str) -> list[tuple[int, int]]:
        r"""Find the live code in the next line of the source.

        Parameters
        ----------
        line
            The next line of the source, without its newline.

        Returns
        -------
        spans
            The start and end of each part of the line that is live code.
            The commands `\begin{name}` and `\end{name}` of a skipped environment are live,
            while the contents of the environment, comments and `\verb` are not.
            The last part ends with `\end{document}`, when the line contains it.
        """
        self.end_input = None
        spans = []
        pos = 0
        while not self.ended and pos <= len(line):
            if self.block is not None:
                pos = line.find(rf"\end{{{self.block}}}", pos)
                if pos < 0:
                    break
                self.block = None
            stop, resume = self._find_live_code(line, pos)
            spans.append((pos, stop))
            if resume is None:
                break
            pos = resume
        return spans

    def _find_live_code(self, line: str, pos: int) -> tuple[int, int | None]:
        r"""Find the end of the live code that starts at the top level of a line.

        Parameters
        ----------
        line
            The line, without its newline.
        pos
            The position at the top level from which to search.

        Returns
        -------
        stop
            The end of the live code that starts at `pos`.
        resume
            The position after `\verb` or after the opening of a skipped environment,
            from which to continue, or `None` when the rest of the line is not live code.
        """
        for match in RE_TOKEN.finditer(line, pos):
            word = match.group("word")
            if word is None:
                if match.group() == "%":
                    return match.start(), None
            elif word == "endinput":
                if self.end_input is None:
                    self.end_input = match.start()
            elif word == "verb":
                # The delimiter follows the optional star immediately.
                start = match.end() + (1 if line.startswith("*", match.end()) else 0)
                delimiter = line[start : start + 1]
                if delimiter.strip() != "":
                    close = line.find(delimiter, start + 1)
                    if close >= 0:
                        return match.start(), close + 1
                # Without a closing delimiter, LaTeX rejects the source,
                # and the rest of the line is kept as live code.
            elif word in ("begin", "end"):
                name = RE_ENVIRONMENT_NAME.match(line, match.end())
                if name is None:
                    continue
                if word == "begin" and name.group(1) in self.environments:
                    self.block = name.group(1)
                    return name.end(), name.end()
                if word == "end" and name.group(1) == "document":
                    self.end_document = match.start()
                    return name.end(), None
        return len(line), None


def cleanup_path(path: str) -> Path | None:
    r"""Clean up a path of a dependency extracted from a LaTeX source.

    As in LaTeX, quotes are removed, e.g. `"my chapters/ch"` becomes `my chapters/ch`.
    The `\subfix` command of the `subfiles` package is replaced by the path it fixes,
    because the path is already interpreted relative to the directory of the subfile.
    No extension is added, see
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].

    Parameters
    ----------
    path
        The path derived from the LaTeX source.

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
    return Path(path.strip()).normpath()


def find_packages(code: str) -> set[str]:
    r"""Find the packages loaded with `\usepackage` or `\RequirePackage`.

    Parameters
    ----------
    code
        The live code of a LaTeX source.

    Returns
    -------
    packages
        The names of the packages.
    """
    return {
        package.strip() for packages in RE_PACKAGES.findall(code) for package in packages.split(",")
    }


def iter_latex_references(tex_no_comments: str) -> Iterator[str]:
    r"""Loop over the references to files that are not LaTeX sources, e.g. figures.

    The LaTeX sources read by inclusion commands are found with `RE_INCLUSION`,
    and the files of `\bibliography` with `iter_latex_bibliographies()`.

    Parameters
    ----------
    tex_no_comments
        The live code of a LaTeX source.

    Yields
    ------
    filename
        The file name as written in the source, which may include a directory.
    """
    yield from RE_VERBATIMINPUT.findall(tex_no_comments)
    yield from RE_INCLUDEGRAPHICS.findall(tex_no_comments)
    yield from RE_LISTING.findall(tex_no_comments)
    yield from RE_INCLUDPDF.findall(tex_no_comments)


def iter_latex_bibliographies(tex_no_comments: str) -> Iterator[str]:
    r"""Loop over the files of `\bibliography`, each of its comma-separated names separately.

    Parameters
    ----------
    tex_no_comments
        The live code of a LaTeX source.

    Yields
    ------
    filename
        The file name as written in the source, which may include a directory.
    """
    for fn_incs in RE_BIBLIOGRAPHY.findall(tex_no_comments):
        for fn_inc in fn_incs.split(","):
            if fn_inc.strip():
                yield fn_inc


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
    path = (root / name).normpath()
    return LatexInclusion(path, root, include, command.startswith("subfile"))


def find_latex_inclusion(code: str, tex_root: Path) -> LatexInclusion | None:
    r"""Find the inclusion command on a line of LaTeX source code that contains nothing else.

    Parameters
    ----------
    code
        The live code of a line of LaTeX source, see `LatexLexer`,
        without leading or trailing whitespace.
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
        The live code of a LaTeX source, see `LatexLexer`,
        and the lines with `%STEPUP` markers, which are then selected in the same way.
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


def read_until_end(code: str, environments: frozenset[str]) -> tuple[str, bool]:
    r"""Cut live code after the line where LaTeX stops reading it.

    LaTeX stops after the line with the first `\endinput`, of which it still reads the rest,
    and at the first `\end{document}`.
    The code may be a part selected with `select_latex_part()`,
    because live code is lexed again into the same live code.

    Parameters
    ----------
    code
        The live code of a LaTeX source, see `LatexLexer`.
    environments
        The names of the skipped environments, see `LatexLexer`.

    Returns
    -------
    code_read
        The lines of `code` up to the line where LaTeX stops reading.
    ended
        `True` when LaTeX stops at an `\end{document}`.
    """
    lexer = LatexLexer(environments)
    lines = code.split("\n")
    for iline, line in enumerate(lines):
        lexer.live_spans(line)
        if lexer.ended or lexer.end_input is not None:
            return "\n".join(lines[: iline + 1]), lexer.ended
    return code, False


def parse_marker(line: str) -> tuple[str, str]:
    """Parse a line that starts with `%STEPUP` or `%REPREP` and is not a `%STEPUP ignore` line.

    The syntax of the markers is documented in `compile_latex()` of `stepup.report.api`.

    Parameters
    ----------
    line
        The line, without its newline.

    Returns
    -------
    kind
        The word after `%STEPUP`: `inp`, `out` or `vol`.
    path
        The path in the marker, without surrounding whitespace.

    Raises
    ------
    ValueError
        When the line is not a valid marker, with the reason in the message.
    """
    match = RE_MARKER.fullmatch(line)
    if match is not None:
        return match.group(1), match.group(2)
    if line.lstrip().startswith("%REPREP"):
        raise ValueError("Replace `%REPREP` by `%STEPUP`, because the markers are renamed.")
    match = RE_MARKER_WORD.match(line)
    word = match.group(1)
    if word not in ("inp", "out", "vol"):
        found = "no word" if word is None else f"{word!r}"
        raise ValueError(
            f"`%STEPUP` must be followed by `inp`, `out`, `vol` or `ignore`, found {found}."
        )
    if "%" in line[match.end() :]:
        raise ValueError("The path contains a `%`, which is not allowed.")
    raise ValueError("The marker has no path.")


@attrs.frozen
class LatexDeps:
    """The dependencies of a LaTeX document, found by `scan_latex_deps()`.

    Each field is sorted.
    Neither `inp` nor `bib` contains the files in `out` or `vol`,
    because the compilation itself writes these files before reading them,
    e.g. with shell escape.
    """

    inp: tuple[Path, ...] = attrs.field()
    """Files read by the LaTeX source, excluding BibTeX databases."""

    bib: tuple[Path, ...] = attrs.field()
    """BibTeX databases referenced by the LaTeX source."""

    out: tuple[Path, ...] = attrs.field()
    """Files declared with a `%STEPUP out` comment in the LaTeX source."""

    vol: tuple[Path, ...] = attrs.field()
    """Files declared with a `%STEPUP vol` comment in the LaTeX source."""


def scan_latex_deps(
    path_tex: StrPath, tex_root: StrPath | None = None, do_amend: bool = True
) -> LatexDeps:
    r"""Scan LaTeX source code for dependencies.

    The files included with `\input`, `\include`, the commands of the `import` package
    and the commands `\subfile` and `\subfileinclude` of the `subfiles` package
    are scanned recursively, following the rules in
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
    As in LaTeX, only the body of a file included with `\subfile` is scanned.
    A subfile compiled on its own, i.e. one with the class `subfiles`,
    also depends on the main file and on the files referenced in the preamble of the main file.
    Comments, skipped environments, `\verb`, the code after `\end{document}`
    and the lines after `\endinput` are not scanned, see
    [Code Skipped in LaTeX Sources][stepup.report.api--code-skipped-in-latex-sources].

    Parameters
    ----------
    path_tex
        The path to the LaTeX source to scan.
    tex_root
        The directory with respect to which the latex file references should be interpreted.
        When `None`, the directory of `path_tex` is used.
    do_amend
        When `True`, the scanned TeX files are amended as inputs of the current step.

    Returns
    -------
    deps
        The files read and written by the LaTeX document.

    Raises
    ------
    ReportedError
        When a LaTeX source is not valid UTF-8,
        or when a line that starts with `%STEPUP` or `%REPREP` is not a valid marker.
    """
    path_tex = Path(path_tex)
    tex_root = path_tex.parent.normpath() if tex_root is None else Path(tex_root)
    scan = _scan_latex(path_tex, tex_root)
    if len(scan.marker_errors) > 0:
        raise ReportedError("\n".join(scan.marker_errors.values()))
    bib_root = scan.bib_root(tex_root)
    bib = {((root if bib_root is None else bib_root) / path).normpath() for root, path in scan.bib}
    written = scan.out | scan.vol

    # Filter dependencies to exclude global files
    inp = filter_dependencies(scan.inp - written)
    bib = filter_dependencies(bib - written)
    if do_amend:
        amend(inp=[path for path in inp if lower_extension(path) == ".tex"])

    return LatexDeps(
        tuple(sorted(inp)), tuple(sorted(bib)), tuple(sorted(scan.out)), tuple(sorted(scan.vol))
    )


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

    Raises
    ------
    ReportedError
        When a LaTeX source is not valid UTF-8.
    """
    return _scan_latex(Path(path_tex).normpath(), None).roots


@attrs.frozen
class LatexDocument:
    """Properties of a LaTeX document that affect how its sources are read."""

    bib_root: Path | None = attrs.field()
    r"""The directory with respect to which the files of `\bibliography` are interpreted.

    It is the directory of the main file,
    or `None` when the document loads the `subfiles` package,
    which makes the files of `\bibliography` relative to the root directory
    of the source that contains the command.
    The rule is explained in the section
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources]
    of the API documentation.
    """

    environments: frozenset[str] = attrs.field()
    """The names of the skipped environments, to be passed to `LatexLexer`."""


def scan_latex_document(path_tex: Path) -> LatexDocument:
    """Scan the sources of a LaTeX document for the properties that affect how they are read.

    Parameters
    ----------
    path_tex
        The path to the main LaTeX source.

    Returns
    -------
    document
        The properties of the document.

    Raises
    ------
    ReportedError
        When a LaTeX source is not valid UTF-8.
    """
    path_tex = Path(path_tex)
    tex_root = path_tex.parent.normpath()
    scan = _scan_latex(path_tex, tex_root)
    return LatexDocument(scan.bib_root(tex_root), scan.environments)


def _scan_latex(path_tex: Path, tex_root: Path | None) -> "_LatexScan":
    """Scan a main LaTeX source and the sources it includes.

    The packages and declarations that define the skipped environments
    may come after the code in which they are used, e.g. for a subfile compiled on its own.
    They are found in a first scan, after which the sources are scanned again
    when they change the skipped environments.

    Parameters
    ----------
    path_tex
        The path to the main LaTeX source.
    tex_root
        The root directory of the main source, or `None` for the directory of `path_tex`.

    Returns
    -------
    scan
        The completed scan.
    """
    scan = _LatexScan(VERBATIM_ENVIRONMENTS)
    scan.scan_source(path_tex, tex_root, "all")
    environments = scan.skipped_environments()
    if environments != scan.environments:
        scan = _LatexScan(environments)
        scan.scan_source(path_tex, tex_root, "all")
    return scan


@attrs.define
class _LatexScan:
    """The dependencies collected while LaTeX sources are scanned recursively."""

    environments: frozenset[str] = attrs.field()
    """The names of the skipped environments, see `LatexLexer`."""

    inp: set[Path] = attrs.field(factory=set)
    """The files read by the scanned sources, see `LatexDeps`."""

    out: set[Path] = attrs.field(factory=set)
    """The files declared with a `%STEPUP out` comment, see `LatexDeps`."""

    vol: set[Path] = attrs.field(factory=set)
    """The files declared with a `%STEPUP vol` comment, see `LatexDeps`."""

    roots: dict[Path, Path] = attrs.field(factory=dict)
    """The root directory of each source, see `find_latex_roots()`."""

    marker_errors: dict[tuple[Path, int], str] = attrs.field(factory=dict)
    """The message for each invalid marker, by source and line number.

    A source may be scanned several times, e.g. for different parts,
    so the same invalid marker is found more than once.
    """

    bib: list[tuple[Path, Path]] = attrs.field(factory=list)
    r"""The files of `\bibliography`, each with the root directory of its source.

    They are resolved after the scan, see `bib_root()`.
    """

    subfiles: bool = attrs.field(default=False)
    """When `True`, a scanned source loads or uses the `subfiles` package."""

    packages: set[str] = attrs.field(factory=set)
    """The packages loaded by the scanned sources."""

    excluded_comments: set[str] = attrs.field(factory=set)
    r"""The environments declared with `\excludecomment` of the `comment` package."""

    included_comments: set[str] = attrs.field(factory=set)
    r"""The environments declared with `\includecomment` or `\specialcomment`."""

    scanned: dict[tuple[Path, Path, str, bool], bool] = attrs.field(factory=dict)
    """The result of `scan_source()` for the arguments with which it was called.

    The result is `False` while the source is being scanned,
    so that sources including each other are scanned once.
    """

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

    def skipped_environments(self) -> frozenset[str]:
        """Return the names of the environments skipped according to the scanned sources.

        Returns
        -------
        environments
            The names of the skipped environments, see `LatexLexer`.
        """
        comments = set()
        if "comment" in self.packages:
            comments.update(self.excluded_comments)
        if not self.packages.isdisjoint({"comment", "verbatim"}):
            comments.add("comment")
        return VERBATIM_ENVIRONMENTS | (comments - self.included_comments)

    def scan_source(
        self, path_tex: Path, tex_root: Path | None, part: str, in_subfile: bool = False
    ) -> bool:
        r"""Add the dependencies of a LaTeX source, and of the sources it includes.

        A source is scanned only once with the same arguments,
        also when sources include each other.

        Parameters
        ----------
        path_tex
            The path to the LaTeX source to scan. Nothing is added when it does not exist.
        tex_root
            The directory with respect to which the latex file references should be interpreted.
            When `None`, the directory of `path_tex` is used.
        part
            The part of the source that LaTeX reads, see `select_latex_part()`.
        in_subfile
            When `True`, `path_tex` is included by a subfile that starts with `\documentclass`,
            directly or through other sources.

        Returns
        -------
        ended
            `True` when LaTeX stops reading the document at an `\end{document}` in the part,
            or in a source it includes, so that the code after it is not read.
            In a subfile that starts with `\documentclass`, and in the sources it includes,
            `\end{document}` only ends the source that contains it, after the rest of its line.
        """
        tex_root = path_tex.parent.normpath() if tex_root is None else tex_root
        key = (path_tex, tex_root, part, in_subfile)
        if key in self.scanned:
            return self.scanned[key]
        self.scanned[key] = False
        ended = self._scan_source(path_tex, tex_root, part, in_subfile)
        self.scanned[key] = ended
        return ended

    def _scan_source(self, path_tex: Path, tex_root: Path, part: str, in_subfile: bool) -> bool:
        """Scan a LaTeX source, see `scan_source()`."""
        self.roots.setdefault(path_tex, tex_root)
        if not path_tex.is_file():
            return False
        lexer = LatexLexer(self.environments)
        lines = []
        lines_endinput = []
        # The line number and the line of each marker.
        markers = []
        with io.StringIO(read_text_utf8(path_tex)) as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.removesuffix("\n")
                if lexer.block is None:
                    if RE_IGNORE.search(line):
                        continue
                    if RE_MARKER_START.match(line):
                        # Kept in place, so that the selection of the part applies to the markers.
                        lines.append(f"%STEPUP {len(markers)}")
                        markers.append((lineno, line))
                        continue
                spans = lexer.live_spans(line)
                # Separate the parts, so that removing `\verb` cannot join two commands.
                code = " ".join(line[start:stop] for start, stop in spans)
                if code.strip() != "":
                    lines.append(code.rstrip())
                if lexer.ended:
                    # The code of the line without `\end{document}`, for a source in a subfile.
                    start, stop = spans[-1]
                    rest_spans = LatexLexer(self.environments).live_spans(line[stop:])
                    lines_endinput = [
                        *lines[:-1],
                        " ".join(
                            [line[a:b] for a, b in spans[:-1]]
                            + [line[start : lexer.end_document]]
                            + [line[stop + a : stop + b] for a, b in rest_spans]
                        ).rstrip(),
                    ]
                    break
        tex = "\n".join(lines)
        if part == "body" and RE_DOCUMENTCLASS.search(tex):
            in_subfile = True
        if in_subfile and lexer.ended:
            # The subfiles package turns the first `\end{document}` in a subfile into `\endinput`,
            # unless a group undoes that, so any `\end{document}` may end only its source.
            # To be safe, the rest of its line and the code after the inclusion are scanned.
            tex = "\n".join(lines_endinput)
        selection, ended = read_until_end(select_latex_part(tex, part), self.environments)
        ended = ended and not in_subfile

        # Process the file references
        for match in RE_INCLUSION.finditer(selection):
            inclusion = parse_latex_inclusion(match, tex_root)
            if inclusion is None:
                continue
            self.inp.add(inclusion.path)
            if inclusion.subfile:
                self.subfiles = True
            part_inc = "body" if inclusion.subfile else "all"
            if self.scan_source(inclusion.path, inclusion.root, part_inc, in_subfile):
                # LaTeX does not read the code after the inclusion.
                selection = selection[: match.end()]
                ended = True
                break
        # The sets for the words after `%STEPUP`, see `parse_marker()`.
        declared = {"inp": self.inp, "out": self.out, "vol": self.vol}
        for index in RE_MARKER_PLACEHOLDER.findall(selection):
            lineno, line = markers[int(index)]
            try:
                kind, path = parse_marker(line)
            except ValueError as exc:
                self.marker_errors[path_tex, lineno] = (
                    f"Invalid marker on line {lineno} of {str(path_tex)!r}: {line.strip()!r}. {exc}"
                )
            else:
                declared[kind].add((tex_root / path).normpath())
        tex_no_comments = RE_MARKER_PLACEHOLDER.sub("", selection)
        packages = find_packages(tex_no_comments)
        if "subfiles" in packages:
            self.subfiles = True
        self.packages.update(packages)
        self.excluded_comments.update(RE_EXCLUDECOMMENT.findall(tex_no_comments))
        self.included_comments.update(RE_INCLUDECOMMENT.findall(tex_no_comments))
        for fn_inc in iter_latex_references(tex_no_comments):
            path_clean = cleanup_path(fn_inc)
            if path_clean is not None:
                self.inp.add((tex_root / path_clean).normpath())
        for fn_inc in iter_latex_bibliographies(tex_no_comments):
            path_clean = cleanup_path(fn_inc)
            if path_clean is not None:
                self.bib.append((tex_root, path_clean))

        # A subfile compiled on its own loads the preamble of the main file.
        # Only the preamble is scanned, because the main file includes the subfile.
        # LaTeX looks for the files in that preamble in the working directory before
        # the directory of the main file, but only the latter is consistent with the main document.
        if part == "all":
            match = RE_SUBFILES_CLASS.search(select_latex_part(tex_no_comments, "preamble"))
            path_clean = None if match is None else cleanup_path(match.group(1))
            if path_clean is not None:
                self.subfiles = True
                path_main = (tex_root / path_clean).normpath()
                self.inp.add(path_main)
                self.scan_source(path_main, path_main.parent.normpath(), "preamble")
        return ended
