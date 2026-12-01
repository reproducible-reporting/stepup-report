# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Converters of StepUp Report, in addition to those in `stepup.core.converters`.

They follow the conventions of the converters of StepUp Core.
This module only imports light modules,
so that `stepup config` can use it to check the environment variables.
"""

import os
from collections.abc import Iterable

from stepup.core.converters import positive_int
from stepup.core.exceptions import StepUpError
from stepup.core.path import lower_extension

__all__ = ("JPEG_QUALITY_MAX", "css_files", "jpeg_quality")


JPEG_QUALITY_MAX = 100
"""The highest JPEG quality, above which PyMuPDF writes the same bytes."""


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
        When a file without a shell variable does not have the extension `.css`.

    Examples
    --------
    >>> css_files('style.css: print.css')
    ['style.css', 'print.css']
    """
    items = value.split(os.pathsep) if isinstance(value, str) else value
    paths = [str(item).strip() for item in items]
    paths = [path for path in paths if len(path) > 0]
    for path in paths:
        if "$" not in path and lower_extension(path) != ".css":
            raise StepUpError(f"must contain only files with the extension `.css`, got {path!r}")
    return paths
