#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("paper.tex", "references.bib", "mystyle.bst")
compile_latex("paper.tex", path_info="current_step_info.json", latex_args="-synctex=1")
