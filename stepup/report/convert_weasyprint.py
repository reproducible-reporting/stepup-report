# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert an HTML document to PDF with WeasyPrint."""

import argparse
import shlex
import sys
from collections.abc import Iterator, Sequence

from bs4 import BeautifulSoup, Tag

from stepup.core.api import amend, getenv
from stepup.core.exceptions import StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    filter_dependencies,
    run_subprocess,
    write_step_info,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .arguments import amend_program, getenv_split_args, split_args
from .hrefs import href_to_local_path

__all__ = ("main",)


@console_script("sr-convert-weasyprint")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-convert-weasyprint` console script."""
    args = parse_args(argv)
    check_input_file(args.html, "html")
    if args.info is not None:
        check_in_step("--info")
    if args.weasyprint is None:
        args.weasyprint = getenv("STEPUP_REPORT_WEASYPRINT", "weasyprint")
    if args.weasyprint_args is None:
        args.weasyprint_args = getenv_split_args("STEPUP_REPORT_WEASYPRINT_ARGS")
    inp_paths = filter_dependencies(search_html_deps(args.html))
    amend(inp=inp_paths)
    words = [amend_program(args.weasyprint), *args.weasyprint_args, args.html, args.path_out]
    run_subprocess(shlex.join(words))
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-convert-weasyprint`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`
        and the words of `--weasyprint-args` in `weasyprint_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-convert-weasyprint",
        description="Convert an HTML document to PDF with WeasyPrint.",
    )
    parser.add_argument("html", type=Path, help="The input HTML file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the HTML file, with the extension .pdf. "
        "When it is a directory, the output has the name of the HTML file, "
        "with the extension .pdf. "
        "A file must have the extension .pdf.",
    )
    parser.add_argument(
        "--weasyprint",
        help="The WeasyPrint executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_WEASYPRINT}, or weasyprint when the variable is not set.",
    )
    parser.add_argument(
        "--weasyprint-args",
        metavar="ARGS",
        help="Additional arguments for WeasyPrint, split like a shell command. "
        "A value that starts with a dash must be given as --weasyprint-args=ARGS. "
        "The default is ${STEPUP_REPORT_WEASYPRINT_ARGS}, "
        "or no additional arguments when the variable is not set.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "including the images and style sheets of the HTML file, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.html, ".html", "html")
        args.path_out = make_path_out(args.html, args.dest, ".pdf", reject_existing_dir=True)
        if args.weasyprint_args is not None:
            args.weasyprint_args = split_args(args.weasyprint_args, "--weasyprint-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


def search_html_deps(path_html: str) -> list[Path]:
    """Search the local files that WeasyPrint loads when it converts an HTML file.

    These are the style sheets, images, embedded objects and attachments.
    Linked pages, e.g. in `<a href>` or `<link rel="next">`, are not loaded and not included.

    Parameters
    ----------
    path_html
        The HTML file to scan.

    Returns
    -------
    paths
        The local files, in the order of their first occurrence.
        A relative reference is resolved against the directory of the HTML file.
    """
    path_html = Path(path_html)
    paths = []
    for href in iter_html_hrefs(path_html):
        local = href_to_local_path(href)
        if local is not None:
            path = path_html.parent / local
            if path not in paths:
                paths.append(path)
    return paths


def iter_html_hrefs(path_html: str) -> Iterator[str]:
    """Iterate over the references to the files that WeasyPrint loads from an HTML file.

    Parameters
    ----------
    path_html
        The HTML file to scan.

    Yields
    ------
    href
        A reference as it appears in the HTML file, with surrounding whitespace removed.
    """
    with open(path_html, "rb") as fh:
        soup = BeautifulSoup(fh.read(), "html.parser")
    for tag in soup.find_all(["img", "embed", "object", "link", "a"]):
        match tag.name:
            case "img" | "embed":
                href = tag.get("src")
            case "object":
                href = tag.get("data")
            case "link":
                rel = _get_rel(tag)
                loaded = ("stylesheet" in rel and "alternate" not in rel) or "attachment" in rel
                href = tag.get("href") if loaded else None
            case "a":
                href = tag.get("href") if "attachment" in _get_rel(tag) else None
        if href is not None and href.strip() != "":
            yield href.strip()


def _get_rel(tag: Tag) -> set[str]:
    """Return the lowercase link types in the `rel` attribute of an HTML element."""
    rel = tag.get("rel", [])
    if isinstance(rel, str):
        rel = rel.split()
    return {token.lower() for token in rel}


if __name__ == "__main__":
    sys.exit(main())
