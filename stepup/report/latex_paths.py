# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Manipulate paths written in LaTeX source.

A path in LaTeX source always uses `/` as the separator, on every platform,
and a backslash in it starts a macro, such as `\jobname`.
The functions of `posixpath` treat only `/` as a separator on every platform,
so they keep such a backslash,
whereas `Path` of `stepup.core.path` turns it into a separator on Windows.
"""

import posixpath
import sys

__all__ = ("is_absolute_latex_path", "join_latex_path")


def join_latex_path(prefix: str, path: str) -> str:
    """Join a relative directory and a relative path in LaTeX source, normalizing the result.

    Parameters
    ----------
    prefix
        A relative directory, with `/` as the separator.
    path
        A relative path from LaTeX source.

    Returns
    -------
    joined
        The normalized concatenation of `prefix` and `path`.
    """
    # The concatenation in `posixpath.join` keeps the type of `prefix`,
    # and a `Path` of `stepup.core.path` turns a backslash into a separator on Windows.
    return posixpath.normpath(posixpath.join(str(prefix), path))


def is_absolute_latex_path(path: str) -> bool:
    """Test whether a path in LaTeX source starts with `/`, or on Windows, with a drive and `/`."""
    if sys.platform == "win32" and path[1:3] == ":/":
        return True
    return posixpath.isabs(path)
