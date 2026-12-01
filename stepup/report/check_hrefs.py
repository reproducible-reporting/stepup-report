# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Offline checker for hyper references."""

import argparse
import re
import sys
from collections.abc import Sequence

import attrs
import cattrs.preconf.pyyaml
import pymupdf
from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

from stepup.core.api import amend, getenv
from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, check_extension

from .config_file import load_config_file

__all__ = ("main",)


@console_script("sr-check-hrefs")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-check-hrefs` console script."""
    args = parse_args(argv)
    check_input_file(args.src, "src")
    if args.config is None:
        args.config = getenv("STEPUP_REPORT_CHECK_HREFS_CONFIG", "check_hrefs.yaml", back=True)
        amend(inp=args.config)
    else:
        check_input_file(args.config, "--config")
    config = load_config(args.config)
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
        help="Configuration YAML file. "
        "The default is ${STEPUP_REPORT_CHECK_HREFS_CONFIG}, "
        "or check_hrefs.yaml when the variable is not set.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.src, (".md", ".html", ".pdf"), "src")
    except PathError as exc:
        parser.error(str(exc))
    return args


@attrs.define
class Config:
    accept: set[str] = attrs.field(factory=set)
    subs: list[tuple[str, str]] = attrs.field(factory=list)


def load_config(path_config) -> Config:
    converter = cattrs.preconf.pyyaml.PyyamlConverter(forbid_extra_keys=True)
    return load_config_file(path_config, Config, converter)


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
    return [HRef(link.attrs["href"]) for link in soup.find_all("a")]


def collect_hrefs_html(fn_html: str) -> list[HRef]:
    """Find all hyper references in a HTML file."""
    with open(fn_html, encoding="utf-8") as fh:
        soup = BeautifulSoup(fh.read(), "html.parser")
    return [HRef(link.attrs["href"]) for link in soup.find_all("a")]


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
    """Check the hyper references."""
    seen = set()
    some_failed = False
    for href in hrefs:
        if href.url in seen:
            continue
        some_failed |= check_href(href, root, accept)
        seen.add(href.url)
    if some_failed:
        raise ReportedError("Some hyper references were invalid.")


def check_href(href: HRef, root: Path, accept: set[str]) -> bool:
    """Check a hyper reference and return True if an error was found."""
    if href.url.startswith("mailto:"):
        return False
    if "://" in href.translated:
        if href.translated in accept:
            return False
        print(f"FAILED LINK: {href.url}", file=sys.stderr)
        return True
    path = (root / Path(href.translated)).normpath()
    amend(inp=path)
    return False


if __name__ == "__main__":
    sys.exit(main())
