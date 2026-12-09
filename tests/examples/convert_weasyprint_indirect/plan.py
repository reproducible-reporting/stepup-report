#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import convert_weasyprint

static("doc.html", "sub/")
static("sub/a.css", "sub/b.css", "sub/bg.png", "sub/blocks.ttf", "sub/inline.png")
static("sub/insvg.png", "sub/pic.svg")
convert_weasyprint("doc.html", path_info="current_step_info.json")
