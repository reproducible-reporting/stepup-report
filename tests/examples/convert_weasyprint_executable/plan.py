#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import convert_weasyprint

static("doc.html", "bin/weasyprint-wrapper")
convert_weasyprint(
    "doc.html", weasyprint="./bin/weasyprint-wrapper", path_info="current_step_info.json"
)
