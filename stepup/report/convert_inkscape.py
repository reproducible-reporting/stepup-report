# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Wrapper for SVG to PDF conversion."""

import argparse
import shlex
import sys
from collections.abc import Iterator, Sequence

from defusedxml import ElementTree

from stepup.core.api import amend, getenv
from stepup.core.extapi import filter_dependencies, run_subprocess
from stepup.core.path import Path, lower_suffix

from .argparse_compat import parse_passthrough_args
from .step_info import write_step_info

__all__ = ("main",)


def main(argv: Sequence[str] | None = None):
    """Main program."""
    args = parse_args(argv)

    path_out = Path(args.path_out)
    suffix = lower_suffix(path_out)
    allowed_extensions = [".pdf", ".png"]
    if suffix not in allowed_extensions:
        raise ValueError(
            f"The output must have one of the following extensions: {allowed_extensions}"
        )
    if args.inkscape is None:
        args.inkscape = getenv("STEPUP_REPORT_INKSCAPE", "inkscape")
    if len(args.inkscape_args) == 0:
        args.inkscape_args = shlex.split(
            getenv(f"STEPUP_REPORT_INKSCAPE_{suffix[1:].upper()}_ARGS", "")
        )
    inp_paths = filter_dependencies(search_svg_deps(args.path_svg))
    amend(inp=inp_paths)
    # SELF_CALL=x works around an Inkscape bug that was observed up to Inkscape 1.4.4,
    # when multiple Inkscape processes are running in parallel.
    # See https://gitlab.com/inkscape/inkscape/-/work_items/4716
    # Inkscape 1.4.4 writes the extension of the export type in lower case,
    # e.g. `fig.png` for `--export-filename=fig.PNG`,
    # so the output is renamed to the spelling that the step declares.
    path_export = Path(path_out.stripext() + suffix)
    path_step_info = args.step_info
    args = [
        "SELF_CALL=x",
        args.inkscape,
        args.path_svg,
        *args.inkscape_args,
        f"--export-filename={path_export}",
        f"--export-type={suffix[1:]}",
    ]
    run_subprocess(shlex.join(args))
    if path_export != path_out:
        path_export.replace(path_out)
    if path_step_info is not None:
        write_step_info(path_step_info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="sr-convert-inkscape",
        description="Convert an SVG to PDF or PNG, with dependency tracking.",
    )
    parser.add_argument("path_svg", help="The input SVG file.")
    parser.add_argument("path_out", help="The output PDF or PNG file.")
    parser.add_argument(
        "inkscape_args",
        nargs="*",
        help="Additional arguments to be passed to inkscape. "
        "E.g. -T (for text to path conversion). "
        "Depending on the output extension, "
        "the default is `${STEPUP_REPORT_INKSCAPE_PDF_ARGS}` or "
        "`${STEPUP_REPORT_INKSCAPE_PNG_ARGS}`, if the environment variable is defined.",
    )
    parser.add_argument(
        "--inkscape",
        help="The inkscape executable to use. "
        "Defaults to `${STEPUP_REPORT_INKSCAPE}` variable "
        "or `inkscape` if the variable is unset.",
    )
    parser.add_argument(
        "--step-info",
        help="Write a step info file with the dependencies of the step, "
        "including the images in the SVG file, useful for archiving.",
    )
    return parse_passthrough_args(parser, argv)


def search_svg_deps(src: str) -> list[str]:
    """Search implicit dependencies in SVG files, specifically (recursively) included images."""
    implicit = []
    todo = [src]
    idep = 0
    while idep < len(todo):
        path_svg = Path(todo[idep])
        for href in iter_svg_image_hrefs(path_svg):
            if href.startswith("file://"):
                href = href[7:]
            if "://" not in href:
                if not href.startswith("/"):
                    href = path_svg.parent / href
                implicit.append(href)
                if lower_suffix(href) == ".svg":
                    todo.append(href)
        idep += 1
    return implicit


def iter_svg_image_hrefs(path_svg: str) -> Iterator[str]:
    with open(path_svg, "rb") as fh:
        for event, elem in ElementTree.iterparse(fh, events=("start",)):
            if event == "start":
                tag = elem.tag.rpartition("}")[2]
                if tag == "image":
                    for key in "href", "{http://www.w3.org/1999/xlink}href":
                        href = elem.attrib.get(key)
                        if href is not None and "data:image" not in href:
                            yield href
                            break
            elem.clear()


if __name__ == "__main__":
    sys.exit(main())
