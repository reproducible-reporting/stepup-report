# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert a Markdown file to HTML."""

import argparse
import html
import sys
from collections.abc import Iterable, Sequence

import yaml
from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

from stepup.core.api import amend, getenv
from stepup.core.exceptions import ConfigError, PathError, ReportedError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    filter_dependencies,
    write_step_info,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash
from stepup.core.render_jinja import render_jinja_str

from .arguments import check_css_path
from .converters import css_files
from .output_files import prepare_output, report_write_error
from .text_files import read_text_utf8

__all__ = ("main",)


class FrontMatterError(ReportedError, ValueError):
    """The front matter of a Markdown file is not a valid header."""


@console_script("sr-convert-markdown")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-convert-markdown` console script."""
    args = parse_args(argv)
    check_input_file(args.markdown, "markdown")
    if args.info is not None:
        check_in_step("--info")
    if args.css is None:
        args.css = getenv("STEPUP_REPORT_MARKDOWN_CSS", multi=True, back=True)
        try:
            css_files(args.css)
        except ValueError as exc:
            raise ConfigError(f"Invalid value of STEPUP_REPORT_MARKDOWN_CSS: {exc}") from exc
        amend(inp=args.css)
    else:
        for path_css in args.css:
            check_input_file(path_css, "--css")
    text_md = read_text_utf8(args.markdown)
    try:
        text_html = convert_markdown(text_md, args.css, args.path_out.parent)
    except FrontMatterError as exc:
        raise FrontMatterError(f"{args.markdown}: {exc}") from exc
    prepare_output(args.path_out)
    with (
        report_write_error(args.path_out),
        open(args.path_out, "w", encoding="utf-8", newline="\n") as fh,
    ):
        fh.write(text_html)
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-convert-markdown`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-convert-markdown", description="Convert a Markdown file to HTML."
    )
    parser.add_argument("markdown", type=Path, help="The input Markdown file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the Markdown file, "
        "with the extension .html. "
        "When it is a directory, the output has the name of the Markdown file, "
        "with the extension .html. "
        "A file must have the extension .html.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--css",
        type=Path,
        nargs="+",
        action="extend",
        metavar="PATH",
        help="Local CSS files to link to in the HTML header. URLs are not accepted. "
        "This option takes one or more files and can be repeated. "
        "The default is ${STEPUP_REPORT_MARKDOWN_CSS}, "
        "or no CSS files when the variable is not set. "
        "The variable holds a list of files separated by a colon, or by a semicolon on Windows.",
    )
    group.add_argument(
        "--no-css",
        action="store_const",
        const=[],
        dest="css",
        help="Ignore ${STEPUP_REPORT_MARKDOWN_CSS}. "
        "The CSS files of the Markdown header are still linked to.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "including the CSS files that the HTML file links to, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.markdown, ".md", "markdown")
        args.path_out = make_path_out(args.markdown, args.dest, ".html", reject_existing_dir=True)
        for path_css in args.css or ():
            check_css_path(path_css, "--css")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except PathError as exc:
        parser.error(str(exc))
    return args


HTML_TEMPLATE = """\
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes" />
  <title>{{ title }}</title>
  {{ css | indent(width=2) }}
</head>
<body>
  {{ body | indent(width=2) }}
</body>
</html>
"""


def convert_markdown(
    text_md: str,
    paths_css: str | Iterable[str] = (),
    parent_html: str = "./",
) -> str:
    """Convert Markdown to HTML.

    Parameters
    ----------
    text_md
        The Markdown source text.
    paths_css
        Path of a local CSS file, or a list of multiple such paths,
        to link to in the HTML header.
        CSS files may also be specified in the Markdown header.
    parent_html
        The parent path of the HTML file.
        The CSS paths are rewritten to become relative to this parent path.

    Returns
    -------
    html
        The HTML conversion.

    Raises
    ------
    FrontMatterError
        When the front matter is not valid YAML or not a mapping,
        or when its `css` is not a string or a list of strings.
        Empty front matter is an empty mapping.
    """
    md = MarkdownIt().use(front_matter_plugin).use(anchors_plugin)

    tokens = md.parse(text_md)
    body = md.renderer.render(tokens, md.options, {})
    meta = {}
    if len(tokens) > 0 and tokens[0].type == "front_matter":
        meta = load_front_matter(tokens[0].content)

    parent_html = Path(parent_html)
    paths_doc_css = meta.get("css", [])
    if isinstance(paths_doc_css, str):
        paths_doc_css = [paths_doc_css]
    elif not (
        isinstance(paths_doc_css, list)
        and all(isinstance(path_css, str) for path_css in paths_doc_css)
    ):
        raise FrontMatterError("css in the front matter must be a string or a list of strings.")
    amend(
        inp=filter_dependencies(
            parent_html / path_css for path_css in paths_doc_css if "://" not in path_css
        )
    )

    if isinstance(paths_css, str):
        paths_css = [paths_css]
    paths_css = [Path(path_css).relpath(parent_html) for path_css in paths_css]
    paths_css.extend(paths_doc_css)

    variables = {
        "body": body,
        "title": html.escape(str(meta.get("title", "Untitled"))),
        "css": "\n".join(
            f'<link rel="stylesheet" href="{html.escape(str(path_css))}" />'
            for path_css in paths_css
        ),
    }
    return render_jinja_str(HTML_TEMPLATE, variables, name="HTML_TEMPLATE")


def load_front_matter(text_yaml: str) -> dict:
    """Load the front matter of a Markdown file.

    Parameters
    ----------
    text_yaml
        The YAML source of the front matter, without the `---` delimiters.

    Returns
    -------
    meta
        The mapping of the front matter, which is empty when the YAML source is empty.

    Raises
    ------
    FrontMatterError
        When the front matter is not valid YAML or not a mapping.
    """
    try:
        meta = yaml.safe_load(text_yaml)
    except yaml.YAMLError as exc:
        raise FrontMatterError(f"The front matter is not valid YAML: {exc}") from exc
    if meta is None:
        return {}
    if not isinstance(meta, dict):
        raise FrontMatterError(f"The front matter is not a mapping, but a {type(meta).__name__}.")
    return meta


if __name__ == "__main__":
    sys.exit(main())
