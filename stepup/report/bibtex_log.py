# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Identification of errors in BibTeX logs."""

import re

from .latex_log import DEFAULT_MESSAGE, ErrorInfo

__all__ = ("parse_bibtex_log", "read_bibtex_log_files")


# BibTeX locates most errors with this suffix, either on the line of the message
# or on the next line, when the message ends with a newline.
RE_LOCATION = re.compile(r"---line (?P<line>\d+) of file (?P<src>.+)$")
# Errors found after reading the entire aux file, e.g. a missing `\citation` or `\bibstyle`.
RE_AUX_END = re.compile(r"^I found no .*---while reading file (?P<src>.+)$")
# The files that BibTeX reads, named as in the aux file, with the extension added.
RE_FILE = re.compile(r"^(?:The style file|Database file #\d+): (?P<name>.+)$")


def parse_bibtex_log(path_blg: str) -> ErrorInfo:
    """Parse a BibTeX log file.

    Only the first error in the log file is reported.

    Parameters
    ----------
    path_blg
        The blg file.

    Returns
    -------
    error_info
        The error found in the log file,
        with a message that explains how to proceed when no error could be isolated.
    """
    last_src = None
    last_line = None
    error = False
    recorded = []
    previous = ""
    with open(path_blg, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            line = line.rstrip("\n")
            match = RE_AUX_END.match(line)
            if match is not None:
                last_src = match["src"]
                last_line = None
                recorded = [line]
                error = True
                break
            match = RE_LOCATION.search(line)
            if match is not None:
                last_src = match["src"]
                last_line = int(match["line"])
                recorded = [previous, line] if line.startswith("---") else [line]
            else:
                recorded.append(line)
            if line.startswith("I'm skipping whatever remains"):
                error = True
                break
            previous = line

    message = "\n".join(recorded) if error else DEFAULT_MESSAGE.format(path=path_blg)
    return ErrorInfo("BibTeX", last_src, last_line, message=message)


def read_bibtex_log_files(path_blg: str) -> list[str]:
    """Read the names of the style and database files from a BibTeX log file.

    BibTeX names these files as they appear in the aux file, with the extension `.bst` or `.bib`,
    not with the path at which it found them, e.g. `plain.bst` for a style in the TeX tree.
    (Observed with BibTeX 0.99e of TeX Live 2026.)

    Parameters
    ----------
    path_blg
        The blg file.

    Returns
    -------
    names
        The names of the files, in the order of the log file.
    """
    names = []
    with open(path_blg, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            match = RE_FILE.match(line.rstrip("\n"))
            if match is not None:
                names.append(match["name"])
    return names
