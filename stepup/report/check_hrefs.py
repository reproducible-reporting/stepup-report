# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Check hyper references in a Markdown, HTML or PDF file.

The check is offline, so a remote URL is valid only when the configuration accepts it.
"""

import argparse
import re
import sys
from collections.abc import Sequence

import attrs
import cattrs.preconf.pyyaml
import pymupdf
from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

from stepup.core.api import amend
from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import check_input_file, console_script, filter_dependencies
from stepup.core.path import Path, StrPath, check_extension

from .config_file import load_config_file
from .hrefs import href_to_local_path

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

    A URL that no longer contains `://` after the substitutions is a local path,
    relative to the parent directory of the checked file,
    and becomes an input of the step.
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
        converter = cattrs.preconf.pyyaml.PyyamlConverter(forbid_extra_keys=True)
        return load_config_file(path_config, cls, converter)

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
    translated: str = attrs.field(default=None)
    ignore: bool = attrs.field(default=False, init=False)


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
    """Find all hyper references in a Markdown file."""
    md = MarkdownIt()
    with open(fn_md, encoding="utf-8") as fh:
        html = md.render(fh.read())
    soup = BeautifulSoup(html, "html.parser")
    return [HRef(link.attrs["href"]) for link in soup.find_all("a", href=True)]


def collect_hrefs_html(fn_html: str) -> list[HRef]:
    """Find all hyper references in a HTML file."""
    with open(fn_html, encoding="utf-8") as fh:
        soup = BeautifulSoup(fh.read(), "html.parser")
    return [HRef(link.attrs["href"]) for link in soup.find_all("a", href=True)]


def collect_hrefs_pdf(fn_pdf: str) -> list[HRef]:
    """Find all hyper references in a PDF file."""
    # See https://pymupdf.readthedocs.io/en/latest/page.html#description-of-get-links-entries
    doc = pymupdf.open(fn_pdf)
    hrefs = []
    for page in doc:
        for link in page.get_links():
            if link["kind"] in (pymupdf.LINK_LAUNCH, pymupdf.LINK_GOTOR):
                hrefs.append(HRef(link["file"]))
            elif link["kind"] == pymupdf.LINK_URI:
                hrefs.append(HRef(link["uri"]))
    return hrefs


def make_url_substitutions(hrefs: list[HRef], subs: list[tuple[str, str]]):
    for href in hrefs:
        url = href.url
        if "#" in href.url:
            url = url[: href.url.find("#")]
        for pattern, replacement in subs:
            url = re.sub(pattern, replacement, url)
        href.translated = url


def check_hrefs(hrefs: list[HRef], root: Path, accept: set[str]):
    """Check the hyper references.

    The local files that the hyper references point to are amended as inputs of the step,
    as far as `${STEPUP_PATH_FILTER}` retains them.
    The other local paths, including directories, must exist.
    Links with a scheme that is not `file`, other than a remote URL (e.g. `mailto:` or `tel:`),
    and site-root links (e.g. `/assets/x`) are ignored.
    """
    seen = set()
    some_failed = False
    local_paths = {}
    for href in hrefs:
        if href.url in seen:
            continue
        seen.add(href.url)
        local = href_to_local_path(href.translated)
        if local is not None:
            local_paths.setdefault((root / Path(local)).normpath(), href.url)
        elif ("://" in href.translated or href.translated.startswith("//")) and (
            href.translated not in accept
        ):
            print(f"FAILED LINK: {href.url}", file=sys.stderr)
            some_failed = True
    # A directory cannot be an input, so a link to one is only checked for its existence.
    amend(inp=filter_dependencies(path for path in local_paths if not path.is_dir()))
    # The amended files exist when amend() returns,
    # but the paths that are not amended must be checked here.
    for path, url in local_paths.items():
        if not path.exists():
            print(f"FAILED LINK: {url}", file=sys.stderr)
            some_failed = True
    if some_failed:
        raise ReportedError("Some hyper references were invalid.")


if __name__ == "__main__":
    sys.exit(main())
