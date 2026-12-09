# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert hyper references to local paths."""

import re
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

__all__ = ("href_to_local_path",)

_WINDOWS_DRIVE = re.compile(r"[A-Za-z]:[/\\]")


def href_to_local_path(href: str) -> str | None:
    """Convert a hyper reference to the local path it points to.

    Parameters
    ----------
    href
        A URL or a relative or absolute path, as found in Markdown, HTML, SVG or PDF.

    Returns
    -------
    path
        The percent-decoded path, without query and fragment.
        A relative path is relative to the directory of the file that contains the reference.
        A `file://` URL and a Windows drive path give an absolute path.
        This is `None` when the reference does not point to a local file:
        URLs with another scheme (e.g. `https:`, `mailto:`, `tel:` or `data:`),
        protocol-relative URLs (`//host/x`), site-root links (`/x`),
        and references to the same document (`#top`).
    """
    href = href.strip()
    if href.startswith(("//", "/")):
        return None
    if _WINDOWS_DRIVE.match(href):
        return unquote(re.split(r"[?#]", href, maxsplit=1)[0])
    parts = urlsplit(href)
    if parts.scheme == "file":
        if parts.netloc not in ("", "localhost"):
            return None
        return url2pathname(parts.path) or None
    if parts.scheme != "":
        return None
    return unquote(parts.path) or None
