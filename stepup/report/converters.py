# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Converters of StepUp Report, in addition to those in `stepup.core.converters`.

They follow the conventions of the converters of StepUp Core.
This module only imports light modules,
so that `stepup config` can use it to check the environment variables.
"""

import os
import re
import shlex
from collections.abc import Iterable

from stepup.core.converters import positive_int
from stepup.core.exceptions import StepUpError
from stepup.core.path import lower_extension

__all__ = (
    "JPEG_QUALITY_MAX",
    "LATEX_MAXREP_MIN",
    "css_files",
    "is_url",
    "jpeg_quality",
    "latex_args",
    "latex_maxrep",
)


JPEG_QUALITY_MAX = 100
"""The highest JPEG quality, above which PyMuPDF writes the same bytes."""

LATEX_MAXREP_MIN = 2
"""The lowest maximum number of LaTeX runs.

`sr-compile-latex` removes the aux file before the first run,
and detects convergence by comparing the aux files of two consecutive runs.
"""


def jpeg_quality(value: str | int) -> int:
    """Convert a value to a JPEG quality, an integer from 1 to 100.

    Parameters
    ----------
    value
        The value to convert, e.g. `"80"` or `80`.

    Returns
    -------
    quality
        The JPEG quality.

    Raises
    ------
    StepUpError
        When the value is not an integer or is not in the range from 1 to 100.

    Examples
    --------
    >>> jpeg_quality('80')
    80
    """
    quality = positive_int(value)
    if quality > JPEG_QUALITY_MAX:
        raise StepUpError(f"must be at most {JPEG_QUALITY_MAX}, got {value!r}")
    return quality


def latex_maxrep(value: str | int) -> int:
    """Convert a value to the maximum number of LaTeX runs, an integer of at least 2.

    Parameters
    ----------
    value
        The value to convert, e.g. `"5"` or `5`.

    Returns
    -------
    maxrep
        The maximum number of LaTeX runs.

    Raises
    ------
    StepUpError
        When the value is not an integer or is less than 2.

    Examples
    --------
    >>> latex_maxrep('5')
    5
    """
    message = f"must be an integer of at least {LATEX_MAXREP_MIN}, got {value!r}"
    try:
        maxrep = int(value)
    except ValueError as exc:
        raise StepUpError(message) from exc
    if maxrep < LATEX_MAXREP_MIN:
        raise StepUpError(message)
    return maxrep


def css_files(value: str | Iterable[str]) -> list[str]:
    """Convert a list of CSS files and check that each file has the extension `.css`.

    Parameters
    ----------
    value
        The files to convert, as a list or as a string with the files separated by `os.pathsep`,
        which is `:` on POSIX systems and `;` on Windows.
        Leading and trailing whitespace is removed from each file, and empty items are skipped,
        as [`getenv()`][stepup.core.api.getenv] does with `multi=True`.
        A file with a shell variable is not checked,
        because the extension may only be known after the substitution.

    Returns
    -------
    paths
        The CSS files.

    Raises
    ------
    StepUpError
        When a file is a URL, see `is_url()`,
        or when a file without a shell variable does not have the extension `.css`.

    Examples
    --------
    >>> css_files('style.css: print.css')
    ['style.css', 'print.css']
    """
    items = value.split(os.pathsep) if isinstance(value, str) else value
    paths = [str(item).strip() for item in items]
    paths = [path for path in paths if len(path) > 0]
    for path in paths:
        if is_url(path):
            raise StepUpError(f"must contain only local files, not URLs, got {path!r}")
        if "$" not in path and lower_extension(path) != ".css":
            raise StepUpError(f"must contain only files with the extension `.css`, got {path!r}")
    return paths


_URL_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+.-]+:/")


def is_url(path: str) -> bool:
    """Tell whether a path is a URL with a scheme, e.g. `https://example.com/style.css`.

    A scheme has at least two characters, so a Windows drive letter is not a scheme.
    The URL may have only one slash after the scheme,
    because the normalization of a path collapses `//` into `/`.

    Parameters
    ----------
    path
        The path to test.

    Returns
    -------
    url
        `True` when `path` starts with a scheme followed by `:/`.

    Examples
    --------
    >>> is_url("https://example.com/style.css")
    True
    >>> is_url("C:/style.css")
    False
    """
    return _URL_PATTERN.match(path) is not None


_LATEX_REASON_ERRORS = (
    "sr-compile-latex sets -interaction=errorstopmode and -file-line-error itself "
    "to locate LaTeX errors"
)
_LATEX_REASON_OUTPUTS = (
    "sr-compile-latex needs the PDF and aux files named after the main source, in its directory"
)
_REJECTED_LATEX_OPTIONS = (
    ("interaction", 3, _LATEX_REASON_ERRORS),
    ("no-file-line-error-style", 4, _LATEX_REASON_ERRORS),
    ("no-c-style-errors", 4, _LATEX_REASON_ERRORS),
    ("jobname", 1, _LATEX_REASON_OUTPUTS),
    ("job-name", 5, _LATEX_REASON_OUTPUTS),
    ("output-directory", 8, _LATEX_REASON_OUTPUTS),
    ("aux-directory", 2, _LATEX_REASON_OUTPUTS),
    ("output-format", 8, _LATEX_REASON_OUTPUTS),
    ("draftmode", 1, _LATEX_REASON_OUTPUTS),
    ("no-pdf", 5, _LATEX_REASON_OUTPUTS),
)
"""The options of LaTeX that `latex_args()` rejects, with the length of their shortest abbreviation.

See `latex_args()` for the rules from which the lengths follow.
"""


def latex_args(value: str | Iterable[str]) -> list[str]:
    """Convert extra arguments of LaTeX and reject options that conflict with `sr-compile-latex`.

    `sr-compile-latex` runs LaTeX with `-interaction=errorstopmode` and `-file-line-error`,
    which it needs to locate the error of a failed run in the log file.
    It also expects a PDF file and aux files named after the main source, in its directory.
    The following options are therefore rejected:
    `-interaction`, `-no-file-line-error`, `-no-file-line-error-style`,
    `-jobname`, `-output-directory`, `-output-format`, `-draftmode`,
    `-no-pdf` of XeTeX,
    and `-no-c-style-errors`, `-aux-directory` and `-job-name` of MiKTeX.

    The programs of TeX Live accept options with one or two leading dashes,
    and any unambiguous abbreviation of an option, e.g. `-int=nonstopmode`.
    An argument is therefore rejected when, without its leading dashes and its value after `=`,
    it is an abbreviation that selects a rejected option in one of the LaTeX programs,
    or that is ambiguous only among rejected options,
    e.g. `-no-file-line`, which TeX ignores with a warning.
    Other ambiguous abbreviations are accepted,
    e.g. `-output-`, which also matches `-output-comment`.
    For pdfTeX, XeTeX and LuaTeX of TeX Live 2026, and for MiKTeX,
    the shortest rejected abbreviations are `-int`, `-no-f`, `-no-c`,
    `-j`, `-job-n`, `-output-d`, `-au`, `-output-f`, `-d` and `-no-pd`.
    The abbreviation `-no-c` is rejected because MiKTeX reads it as `-no-c-style-errors`,
    although LuaTeX of TeX Live reads it as `-no-check-dvi-total-pages`.

    Parameters
    ----------
    value
        The arguments, as a string that is split like a shell command,
        or as an iterable with one item for each argument.

    Returns
    -------
    words
        One item for each argument.

    Raises
    ------
    StepUpError
        When a string cannot be split like a shell command,
        or when an argument is one of the rejected options.

    Examples
    --------
    >>> latex_args('-shell-escape -synctex=1')
    ['-shell-escape', '-synctex=1']
    """
    if isinstance(value, str):
        try:
            words = shlex.split(value)
        except ValueError as exc:
            raise StepUpError(
                f"cannot be split like a shell command ({exc}), got {value!r}"
            ) from exc
    else:
        words = list(value)
    for word in words:
        if not word.startswith("-"):
            continue
        name = word.removeprefix("-").removeprefix("-").partition("=")[0]
        for option, min_length, reason in _REJECTED_LATEX_OPTIONS:
            if len(name) >= min_length and option.startswith(name):
                raise StepUpError(f"must not contain {word!r}, because {reason}")
    return words
