#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import compile_typst

static("document.typ", "bin/typst-wrapper")
compile_typst("document.typ", "out.pdf", path_info="current_step_info.json")
