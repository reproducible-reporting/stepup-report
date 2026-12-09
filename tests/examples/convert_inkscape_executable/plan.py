#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import convert_inkscape

static("square.svg", "bin/inkscape-wrapper")
convert_inkscape(
    "square.svg", "square.pdf", inkscape="bin/inkscape-wrapper", path_info="current_step_info.json"
)
