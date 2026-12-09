# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The Markdown dialect of StepUp Report."""

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.gfm import gfm_plugin

__all__ = ("make_markdown_parser",)


def make_markdown_parser() -> MarkdownIt:
    """Create a Markdown parser that approximates the rendering of GitHub.

    The dialect is CommonMark, extended with the following syntax of GitHub:

    - tables,
    - strikethrough with one or two tildes, e.g. `~~text~~`,
    - bare URLs, `www.` addresses and email addresses that become links,
    - task list items, e.g. `- [ ] todo` and `- [x] done`,
    - alerts, e.g. a block quote that starts with `> [!NOTE]`,
    - footnotes, e.g. `[^1]` with a definition `[^1]: text`.

    Raw HTML is passed through, also the tags that GitHub filters, e.g. `<script>`.
    Math between dollar signs is not supported.
    A Markdown file may start with front matter,
    i.e. a YAML mapping between two lines with `---`,
    which is parsed into a separate token and is not part of the rendered HTML.
    Every heading gets an `id` attribute,
    derived from its text in the same way as on GitHub.

    Returns
    -------
    md
        The Markdown parser.
    """
    return MarkdownIt().use(gfm_plugin, front_matter=True).use(anchors_plugin, max_level=6)
