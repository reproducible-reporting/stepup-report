#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("sub/paper.tex", "sub/references.bib", "bin/latex-wrapper", "bin/bibtex-wrapper")
compile_latex(
    "sub/paper.tex", latex="${WRAPPERS}/latex-wrapper", path_info="current_step_info.json"
)
