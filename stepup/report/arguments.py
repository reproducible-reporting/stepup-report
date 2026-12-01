# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Checks and defaults that API functions share with their console scripts.

This module does not import slow packages such as PyMuPDF,
so that it does not slow down a plan that uses StepUp Report.
"""

from stepup.core.exceptions import StepUpError
from stepup.core.path import Path, StrPath, coerce_path, lower_suffix, make_path_out

__all__ = ("DEFAULT_MAXREP", "check_raster_args", "has_page_placeholder", "make_path_out_flat")


DEFAULT_MAXREP = 5
"""The default maximum number of repetitions of the LaTeX command."""

PAGE_PLACEHOLDERS = ("{p}", "{0p}", "{t}")
"""Placeholders in the output path of a document, to write one file for each page.

Typst defines them for SVG and PNG output, and `sr-raster-pdf` follows it for PNG output:
`{p}` is the page number, starting from 1,
`{0p}` is the page number padded with zeros to the width of the number of pages,
and `{t}` is the number of pages.
"""


def check_raster_args(path_out: StrPath, resolution: int | None, quality: int | None):
    """Check the arguments of the rasterization of a PDF.

    Parameters
    ----------
    path_out
        The output file, whose extension selects the output format.
    resolution
        The resolution in dots per inch, or `None` for the default.
    quality
        The JPEG quality, or `None` for the default.

    Raises
    ------
    StepUpError
        When `resolution` is not strictly positive,
        or when `quality` is given for PNG output.
    """
    if resolution is not None and resolution <= 0:
        raise StepUpError(f"`resolution` must be strictly positive, got {resolution}.")
    if quality is not None and lower_suffix(path_out) == ".png":
        raise StepUpError("`quality` cannot be used with PNG output.")


def has_page_placeholder(path_out: str) -> bool:
    """Tell whether an output path contains one of the `PAGE_PLACEHOLDERS`.

    The names of the files written to such a path are only known when the step runs.
    """
    return any(placeholder in path_out for placeholder in PAGE_PLACEHOLDERS)


def make_path_out_flat(
    path_tex: StrPath, dest: StrPath | None, *, reject_existing_dir: bool = False
) -> Path:
    """Derive the output file of a flattened LaTeX source from its destination.

    Parameters
    ----------
    path_tex
        The main LaTeX source, whose extension is `.tex`, in any case.
    dest
        Output destination: `None`, a directory (with a trailing slash) or a file.
        When `None`, the output is `{stem}-flat.tex` next to `path_tex`.
        In a directory, the output has the name of `path_tex`.
    reject_existing_dir
        When `True`, reject a `dest` without a trailing slash that is an existing directory,
        see [`make_path_out()`][stepup.core.path.make_path_out].

    Returns
    -------
    path_out
        The output file.

    Raises
    ------
    PathError
        When `dest` is a file without the extension `.tex`,
        when the output is `path_tex` itself,
        or when `reject_existing_dir` is `True` and `dest` is an existing directory
        without a trailing slash.
    """
    if dest is None:
        # `make_path_out()` cannot derive this name, because its default output is `path_tex`.
        path_tex = coerce_path(path_tex)
        return Path(f"{path_tex[:-4]}-flat.tex")
    return make_path_out(path_tex, dest, ".tex", reject_existing_dir=reject_existing_dir)
