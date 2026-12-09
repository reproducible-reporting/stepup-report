# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of errors in LaTeX logs."""

import re

import attrs

from stepup.core.path import Path

__all__ = ("DEFAULT_MESSAGE", "ErrorInfo", "parse_latex_log")


@attrs.frozen
class ErrorInfo:
    """An error extracted from the log file of LaTeX or BibTeX."""

    program: str = attrs.field(validator=attrs.validators.instance_of(str))
    """The name of the program that wrote the log file."""

    src: str | None = attrs.field(
        default=None,
        validator=attrs.validators.optional(attrs.validators.instance_of(str)),
    )
    """The source file in which the error occurred, or `None` when it could not be detected."""

    line: int | None = attrs.field(
        default=None,
        validator=attrs.validators.optional(attrs.validators.instance_of(int)),
    )
    """The line of `src` at which the error occurred, or `None` when it could not be detected."""

    message: str | None = attrs.field(
        default=None,
        validator=attrs.validators.optional(attrs.validators.instance_of(str)),
    )
    """The error message extracted from the log file."""

    def describe(self, path_log: str) -> str:
        """Describe the error in plain text, suitable for a `ReportedError`.

        Parameters
        ----------
        path_log
            The log file from which the error was extracted.

        Returns
        -------
        text
            A header line with the program, the source file, the line and the log file,
            followed by the message on the next lines.
        """
        where = ""
        if self.src is not None:
            where = f" in {self.src}" if self.line is None else f" in {self.src}:{self.line}"
        text = f"{self.program} error{where}, see {path_log}:"
        if self.message is not None:
            text += "\n" + self.message.rstrip()
        return text


DEFAULT_MESSAGE = """\
> The error message could not be isolated from the file {path}.
> You can open the file {path} in a text editor and locate the error manually.
>
> Please open a new issue with the file {path} attached,
> which will help improve the script to detect the error message:
> https://github.com/reproducible-reporting/stepup-report/issues
>
> Thank you very much!
"""

MESSAGE_SUFFIX = """
> If the above extract from the log file can be improved,
> open a new issue with the file {path} attached:
> https://github.com/reproducible-reporting/stepup-report/issues
"""


# The start of an error written by TeX with `-file-line-error`, e.g. `./x.tex:3: Undefined ...`.
# The non-greedy `src` accepts any character in the path, also a colon after a drive letter,
# and stops at the first `:<line>: `, even when the message contains such a pattern.
RE_FILE_LINE_ERROR = re.compile(r"^(?P<src>.+?):(?P<line>\d+): ")

# The path of a file opened by TeX: relative to the current directory, absolute or with a drive.
RE_OPENED_PATH = re.compile(r"^(\.{0,2}/|[A-Za-z]:[/\\])")

# The first line of a box warning, which TeX follows with the typeset text up to an empty line.
RE_BOX_WARNING = re.compile(r"^(Overfull|Underfull) \\[hv]box ")


def parse_latex_log(path_log: str) -> ErrorInfo:
    """Parse the log file of a LaTeX run with the option `-file-line-error`.

    Only the first error in the log file is reported.
    Its message consists of the lines of the error up to the first empty line,
    followed by the two context lines, the first starting with `l.<line>`,
    that show where TeX stopped reading.
    The lines of the log file must not be wrapped,
    see the variable `max_print_line` in the documentation of TeX Live.

    Parameters
    ----------
    path_log
        The log file, in the directory in which LaTeX ran.

    Returns
    -------
    error_info
        The error found in the log file,
        with a message that explains how to proceed when no error could be isolated.
        The source file and the line are those of the first error in the form `file:line: ...`.
        They are `None` when TeX wrote no error in this form,
        which happens when no file is open, e.g. after the end of the main file.
    """
    # LaTeX log files may have encoding errors, so such errors must be ignored.
    with open(path_log, encoding="utf-8", errors="ignore") as fh:
        lines = [line.rstrip() for line in fh]

    workdir = Path(path_log).parent

    # When the first error starts with `!`, the location is that of the next error.
    # LaTeX writes some errors as plain text with a literal `!`,
    # e.g. `! LaTeX Error: File 'x.sty' not found.`,
    # after which it asks for another file name on the terminal.
    # Without input on the terminal, TeX stops with `Emergency stop.` at the same place,
    # in the form `file:line: ...` when a file is open (observed with TeX Live 2026).
    # The typeset text in box warnings may look like an error, e.g. `... at 10:30: ...`,
    # so these warnings are skipped and the source of a `file:line:` error must be plausible.
    first = None
    src = None
    line_number = None
    in_box_warning = False
    for index, line in enumerate(lines):
        if in_box_warning:
            in_box_warning = line != ""
            continue
        if RE_BOX_WARNING.match(line) is not None:
            in_box_warning = True
            continue
        match = RE_FILE_LINE_ERROR.match(line)
        if match is not None and not _is_source(match["src"], workdir):
            match = None
        if first is None and (line.startswith("!") or match is not None):
            first = index
        if match is not None:
            src = match["src"]
            line_number = int(match["line"])
            break
    if first is None:
        return ErrorInfo("LaTeX", message=DEFAULT_MESSAGE.format(path=path_log))
    lines = lines[first:]

    message = "\n".join(_select_message(lines)) + "\n" + MESSAGE_SUFFIX.format(path=path_log)
    return ErrorInfo("LaTeX", src, line_number, message=message)


def _is_source(src: str, workdir: Path) -> bool:
    """Test whether a path in a log file can be a source file opened by TeX.

    Parameters
    ----------
    src
        The path in front of `:<line>: ` in a line of the log file.
    workdir
        The directory in which TeX ran.

    Returns
    -------
    is_source
        `True` when `src` has the form of a path written by TeX for an opened file,
        or when it exists in `workdir`.
    """
    return RE_OPENED_PATH.match(src) is not None or (workdir / src).is_file()


def _select_message(lines: list[str]) -> list[str]:
    """Select the lines of an error message that are worth reporting.

    Parameters
    ----------
    lines
        The lines of the log file, without trailing whitespace,
        starting with the first line of the error.

    Returns
    -------
    selected
        The lines of the error up to the first empty line,
        and the first context line, which starts with `l.`, with the line after it.
        The help text of TeX and LaTeX in between is replaced by one empty line.
    """
    selected = []
    skipping = False
    for index, line in enumerate(lines):
        if line.startswith("l."):
            selected.append(line)
            # TeX shows the context in two lines: the part already read and the part still unread,
            # which is empty after the rstrip when TeX stopped at the end of the line.
            if index + 1 < len(lines) and lines[index + 1] != "":
                selected.append(lines[index + 1])
            break
        if not skipping:
            selected.append(line)
            skipping = line == ""
    while len(selected) > 0 and selected[-1] == "":
        selected.pop()
    return selected
