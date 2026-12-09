#!/usr/bin/env python3
from stepup.core.api import copy, static
from stepup.report.api import convert_weasyprint

static("doc.html", "block.png")
# The conversion is defined first, so it runs before the image is built.
convert_weasyprint("doc.html", path_info="current_step_info.json")
copy("block.png", "built.png")
