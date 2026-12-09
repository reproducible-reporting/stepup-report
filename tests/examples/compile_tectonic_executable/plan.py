#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_tectonic

static("sub/paper.tex", "bin/tectonic-wrapper")
compile_tectonic(
    "sub/paper.tex", tectonic="bin/tectonic-wrapper", path_info="current_step_info.json"
)
