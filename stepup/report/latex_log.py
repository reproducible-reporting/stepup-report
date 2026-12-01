# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of errors in LaTeX logs."""

import re

import attrs

__all__ = ("DEFAULT_MESSAGE", "ErrorInfo", "parse_latex_log")


@attrs.define
class ErrorInfo:
    """An error extracted from the log file of LaTeX or BibTeX."""

    program: str = attrs.field(validator=attrs.validators.instance_of(str))
    """The name of the program that wrote the log file."""

    src: str | None = attrs.field(
        default=None,
        validator=attrs.validators.optional(attrs.validators.instance_of(str)),
    )
    """The source file in which the error occurred, or `None` when it could not be detected."""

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
            A header line with the program, the source file and the log file,
            followed by the message on the next lines.
        """
        where = "" if self.src is None else f" in {self.src}"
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


@attrs.define
class LatexSourceStack:
    stack: list[str] = attrs.field(init=False, default=attrs.Factory(list))
    unfinished: str | None = attrs.field(init=False, default=None)
    unmatched: bool = attrs.field(init=False, default=False)

    @property
    def current(self) -> str | None:
        """The current file to which the error message belongs, or `None` when unknown."""
        if len(self.stack) == 0:
            return None
        return self.stack[-1]

    def feed(self, line: str):
        # Check if we need to anticipate line wrapping
        full = len(line) == 80
        if full:
            # Some exceptions: guess when 80-char lines end exactly with a filename.
            # This is fragile, but LaTeX log files are just a mess to parse.
            for end in ".tex\n", ".sty\n", ".cls\n", ".def\n", ".cfg\n", ".clo\n":
                if line.endswith(end):
                    full = False
                    break

        # Continue from previous line if needed
        if self.unfinished is not None:
            line = self.unfinished + line
            self.unfinished = None

        if full:
            self.unfinished = line[:-1]
            return

        # Update to stack
        brackets = re.findall(r"\((?:(?:\./|\.\./|/)[-_./a-zA-Z0-9]+)?|\)", line)
        for bracket in brackets:
            if bracket == ")":
                if len(self.stack) == 0:
                    self.unmatched = True
                else:
                    del self.stack[-1]
            else:
                if not bracket.startswith("("):
                    raise AssertionError("Inconsistent parenthesis logic in LatexSourceStack")
                self.stack.append(bracket[1:])


def parse_latex_log(path_log: str) -> ErrorInfo:
    """Parse a LaTeX log file.

    Parameters
    ----------
    path_log
        The log file.

    Returns
    -------
    error_info
        The error found in the log file,
        with a message that explains how to proceed when no error could be isolated.
    """
    lss = LatexSourceStack()
    src = None
    record = False
    found_line = False
    recorded = []

    # LaTeX log files may have encoding errors, so such errors must be ignored.
    with open(path_log, encoding="utf-8", errors="ignore") as fh:
        for line in fh.readlines():
            if record:
                recorded.append(line.rstrip())
                if recorded[-1].strip() == "":
                    record = False
                    if found_line:
                        break
            if line.startswith("!"):
                if not record:
                    recorded.append(line.rstrip())
                record = True
                src = lss.current
            elif line.startswith("l."):
                if not record:
                    recorded.append(line.rstrip())
                record = True
                found_line = True
            else:
                lss.feed(line)

    if len(recorded) > 0:
        message = "\n".join(recorded) + MESSAGE_SUFFIX.format(path=path_log)
    else:
        message = DEFAULT_MESSAGE.format(path=path_log)
    if lss.unmatched:
        message += "> [warning: unmatched closing parenthesis]\n"
    return ErrorInfo("LaTeX", src, message=message)


def update_last_src(line, last_src):
    if not ("(" in line or ")" in line or line.startswith("/")):
        last_src = line
    return last_src
