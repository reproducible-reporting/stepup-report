# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Check hyper references in a Markdown, HTML or PDF file.

The check is offline, so a remote URL is valid only when the configuration accepts it.

The following hyper references are checked:

- the `href` attribute of the `<a>` elements in an HTML file,
- the links in a Markdown file, i.e. the `href` attribute of the `<a>` elements
  in the HTML rendered from it, including bare URLs and `<a>` elements in raw HTML,
- the link annotations in a PDF file with a URI, Launch or GoToR action.

Other references are not checked, e.g. images, style sheets and `<link>` elements.
A future version may check more kinds of references,
as explained on the [Stability](../stability.md#changes-that-are-not-breaking) page.

A link in a Markdown or HTML file and the URI of a link in a PDF file are URLs.
A URL without a scheme or with the `file:` scheme points to a local file.
Its percent-encoding is decoded, and its query and fragment are ignored.
URLs with another scheme that is not remote (e.g. `mailto:` or `tel:`)
and site-root links (e.g. `/assets/x`) are ignored.
The file that a link in a PDF file launches or opens is a path, not a URL,
so it is used as written, and a leading `/` makes it an absolute path.

A relative local path is relative to the parent directory of the checked file.
In a step, the local files become inputs, as far as `${STEPUP_PATH_FILTER}` retains them,
so a file that another step builds makes the step wait for it.
The other local paths, including directories, must exist.
Outside a step, every local path must exist, and each missing one is reported.
A local path with a trailing slash, e.g. `docs/`, must be an existing directory,
also when a file with that name exists.
"""

import argparse
import re
import sys
from collections.abc import Sequence

import attrs
import pymupdf
from bs4 import BeautifulSoup

from stepup.core.api import amend, get_job_i
from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import check_input_file, console_script, filter_dependencies
from stepup.core.path import Path, StrPath, check_extension

from .config_file import load_config_file
from .hrefs import href_to_local_path
from .markdown_parser import make_markdown_parser
from .pdf_files import open_pdf
from .text_files import read_text_utf8

__all__ = ("CheckHrefsConfig", "main")


@console_script("sr-check-hrefs")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-check-hrefs` console script."""
    args = parse_args(argv)
    check_input_file(args.src, "src")
    if args.config is not None:
        check_input_file(args.config, "--config")
    config = CheckHrefsConfig.from_file(args.config)
    hrefs = collect_hrefs(args.src)
    make_url_substitutions(hrefs, config.subs)
    check_hrefs(hrefs, args.src.parent.normpath(), config.accept)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-check-hrefs`."""
    parser = argparse.ArgumentParser(
        prog="sr-check-hrefs", description="Check hyper references in a Markdown, HTML or PDF file."
    )
    parser.add_argument(
        "src", type=Path, help="The Markdown, HTML or PDF file whose hyper references are checked."
    )
    parser.add_argument(
        "--config",
        metavar="PATH",
        type=Path,
        help="The YAML configuration file. "
        "When omitted, no substitutions are made and no remote URLs are accepted.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.src, (".md", ".html", ".pdf"), "src")
        if args.config is not None:
            check_extension(args.config, (".yaml", ".yml"), "--config")
    except PathError as exc:
        parser.error(str(exc))
    return args


@attrs.define
class CheckHrefsConfig:
    """The configuration object controlling the checks of `sr-check-hrefs`."""

    accept: set[str] = attrs.field(factory=set)
    """The remote URLs that are accepted.

    Any other remote URL is reported as invalid, because the check is offline.
    A URL is compared without its fragment and after the substitutions in `subs`.
    """

    subs: list[tuple[str, str]] = attrs.field(factory=list)
    """Pairs of a regular expression and its replacement, applied to each URL in order.

    The substitutions are applied to a URL without its fragment,
    and the result is checked instead of the URL.
    The file that a link in a PDF file launches or opens is not a URL and is not substituted.
    An invalid pattern or replacement is rejected when the configuration is created.
    """

    @classmethod
    def from_file(cls, path_config: StrPath | None) -> "CheckHrefsConfig":
        """Load a configuration from a YAML file.

        Parameters
        ----------
        path_config
            The YAML file.
            When `None`, the defaults are used.

        Returns
        -------
        config
            The configuration.
        """
        if path_config is None:
            return cls()
        return load_config_file(path_config, cls)

    @subs.validator
    def _check_subs(self, attribute: attrs.Attribute, value: list[tuple[str, str]]):
        for pattern, replacement in value:
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"invalid regular expression {pattern!r} in subs: {exc}") from exc
            # As observed with Python 3.15, the replacement is parsed before the search,
            # so an empty string suffices.
            try:
                compiled.sub(replacement, "")
            except (re.error, IndexError) as exc:
                raise ValueError(
                    f"invalid replacement {replacement!r} of {pattern!r} in subs: {exc}"
                ) from exc


@attrs.define
class HRef:
    """A hyper reference to be checked."""

    url: str = attrs.field()
    """The URL, or the path when `is_path` is `True`."""

    is_path: bool = attrs.field(default=False, kw_only=True)
    """When `True`, `url` is a file system path, to which no URL rules apply."""

    translated: str | None = attrs.field(default=None, kw_only=True)
    """The URL without its fragment, after the substitutions of `CheckHrefsConfig.subs`.

    This is `None` until `make_url_substitutions()` sets it,
    and it stays `None` when `is_path` is `True`.
    """


def collect_hrefs(path_src: str) -> list[HRef]:
    """Find all hyper references in one file."""
    extension = check_extension(path_src, (".md", ".html", ".pdf"), "path_src")
    if extension == ".md":
        result = collect_hrefs_md(path_src)
    elif extension == ".html":
        result = collect_hrefs_html(path_src)
    else:
        result = collect_hrefs_pdf(path_src)
    return result


def collect_hrefs_md(fn_md: str) -> list[HRef]:
    """Find all hyper references in a Markdown file.

    The file is parsed in the dialect of `make_markdown_parser()`,
    so bare URLs are links, and the front matter is not searched for links.
    """
    html = make_markdown_parser().render(read_text_utf8(fn_md))
    soup = BeautifulSoup(html, "html.parser")
    return [HRef(link.attrs["href"]) for link in soup.find_all("a", href=True)]


def collect_hrefs_html(fn_html: str) -> list[HRef]:
    """Find all hyper references in a HTML file."""
    soup = BeautifulSoup(read_text_utf8(fn_html), "html.parser")
    return [HRef(link.attrs["href"]) for link in soup.find_all("a", href=True)]


def collect_hrefs_pdf(fn_pdf: str) -> list[HRef]:
    """Find all hyper references in a PDF file."""
    # The actions of the links are read from the PDF objects,
    # because PyMuPDF does not preserve them, as observed with PyMuPDF 2.1 and MuPDF 1.28.6.
    # `Page.get_links()` percent-encodes a file name and may keep a fragment,
    # e.g. `rel%20missing.pdf` or `named.pdf#nameddest=dest`,
    # and `Link.uri` turns a relative URI `rel/x.html` into `file://rel/x.html`.
    hrefs = []
    with open_pdf(fn_pdf) as doc:
        for page in doc:
            for xref, annot_type, _ in page.annot_xrefs():
                if annot_type != pymupdf.PDF_ANNOT_LINK:
                    continue
                action = doc.xref_get_key(xref, "A/S")[1]
                if action == "/URI":
                    kind, uri = doc.xref_get_key(xref, "A/URI")
                    if kind == "string":
                        hrefs.append(HRef(uri))
                elif action in ("/Launch", "/GoToR"):
                    path = get_file_spec_path(doc, xref, "A/F")
                    if path:
                        hrefs.append(HRef(path, is_path=True))
    return hrefs


def get_file_spec_path(doc: pymupdf.Document, xref: int, key: str) -> str | None:
    """Get the path of a file specification in a PDF object.

    Parameters
    ----------
    doc
        The PDF document.
    xref
        The cross-reference number of the object that contains the file specification.
    key
        The key of the file specification in the object, e.g. `A/F`.

    Returns
    -------
    path
        The path of the file specification,
        or `None` when the object has no file specification with a path.
    """
    kind, value = doc.xref_get_key(xref, key)
    if kind == "string":
        return value
    if kind in ("dict", "xref"):
        # A dictionary may give the path as Unicode text (UF) or in a byte string (F).
        for subkey in "UF", "F":
            kind, value = doc.xref_get_key(xref, f"{key}/{subkey}")
            if kind == "string":
                return value
    return None


def make_url_substitutions(hrefs: list[HRef], subs: list[tuple[str, str]]):
    """Set the `translated` attribute of each URL to the URL after substitutions.

    Parameters
    ----------
    hrefs
        The hyper references to translate in place.
        Those whose `is_path` is `True` are left unchanged.
    subs
        Pairs of a regular expression and its replacement,
        applied in order to each URL without its fragment.
    """
    for href in hrefs:
        if href.is_path:
            continue
        url = href.url
        if "#" in href.url:
            url = url[: href.url.find("#")]
        for pattern, replacement in subs:
            url = re.sub(pattern, replacement, url)
        href.translated = url


def check_hrefs(hrefs: list[HRef], root: Path, accept: set[str]):
    """Check the hyper references, as described in the docstring of this module."""
    seen = set()
    some_failed = False
    local_paths = {}
    for href in hrefs:
        key = (href.url, href.is_path)
        if key in seen:
            continue
        seen.add(key)
        local = href.url if href.is_path else href_to_local_path(href.translated)
        if local is not None:
            path = Path(local)
            # The trailing slash of a link to a directory does not survive `normpath()`.
            key = (path.endswith("/"), (root / path).normpath())
            local_paths.setdefault(key, href.url)
        elif ("://" in href.translated or href.translated.startswith("//")) and (
            href.translated not in accept
        ):
            print(f"FAILED LINK: {href.url}", file=sys.stderr)
            some_failed = True
    if get_job_i() >= 0:
        # A directory cannot be an input, so a link to one is only checked for its existence.
        amend(
            inp=filter_dependencies(
                path for is_dir, path in local_paths if not (is_dir or path.is_dir())
            )
        )
    # The amended files exist when amend() returns,
    # but the paths that are not amended must be checked here.
    for (is_dir, path), url in local_paths.items():
        if not (path.is_dir() if is_dir else path.exists()):
            print(f"FAILED LINK: {url}", file=sys.stderr)
            some_failed = True
    if some_failed:
        raise ReportedError("Some hyper references were invalid.")


if __name__ == "__main__":
    sys.exit(main())
