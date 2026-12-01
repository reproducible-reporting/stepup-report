#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import convert_markdown

static("source/demo.md", "source/plain.md")
static("common/", "common/demo.css", "common/page.css")
convert_markdown("source/demo.md")
convert_markdown("source/plain.md", paths_css=())
