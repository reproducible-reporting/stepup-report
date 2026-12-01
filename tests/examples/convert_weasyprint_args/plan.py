#!/usr/bin/env python3
from stepup.core.api import copy, static
from stepup.report.api import convert_weasyprint

static("doc.html", "style.css")
copy("style.css", "extra.css")
convert_weasyprint(
    "doc.html",
    inp="extra.css",
    weasyprint_args="--stylesheet extra.css",
    path_info="current_step_info.json",
)
