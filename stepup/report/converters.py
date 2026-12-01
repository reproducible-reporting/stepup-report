# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Converters of StepUp Report, in addition to those in `stepup.core.converters`.

They follow the conventions of the converters of StepUp Core.
This module only imports light modules,
so that `stepup config` can use it to check the environment variables.
"""

from stepup.core.converters import positive_int
from stepup.core.exceptions import StepUpError

__all__ = ("JPEG_QUALITY_MAX", "jpeg_quality")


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
        raise StepUpError(f"must be at most {JPEG_QUALITY_MAX}: {value!r}")
    return quality
