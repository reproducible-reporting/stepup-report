# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert hyper references to local paths."""

import re
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from stepup.core.path import to_slash

__all__ = ("href_to_local_path",)

_WINDOWS_DRIVE = re.compile(r"[A-Za-z]:[/\\]")


def href_to_local_path(href: str, *, site_root_is_file: bool = False) -> str | None:
    """Convert a hyper reference to the local path it points to.

    Parameters
    ----------
    href
        A URL or a relative or absolute path, as found in Markdown, HTML, SVG or PDF.
    site_root_is_file
        When `True`, a site-root link (`/x`) is an absolute path,
        as in a document whose base URL is a `file:` URL.
        When `False`, a site-root link is ignored,
        because the root of the web site is unknown.

    Returns
    -------
    path
        The percent-decoded path, without query and fragment,
        with `/` as separator on every platform.
        A relative path is relative to the directory of the file that contains the reference.
        A `file://` URL and a Windows drive path give an absolute path.
        This is `None` when the reference does not point to a local file:
        URLs with another scheme (e.g. `https:`, `mailto:`, `tel:` or `data:`),
        protocol-relative URLs (`//host/x`),
        site-root links (`/x`) when `site_root_is_file` is `False`,
        and references to the same document (`#top`).
    """
    path = _href_to_os_path(href, site_root_is_file)
    return None if path is None else to_slash(path)


def _href_to_os_path(href: str, site_root_is_file: bool) -> str | None:
    """Convert a hyper reference to a local path, which may contain backslashes on Windows."""
    href = href.strip()
    if href.startswith("//"):
        return None
    if href.startswith("/"):
        return url2pathname(urlsplit(href).path) if site_root_is_file else None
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
