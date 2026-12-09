#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex, sanitize_bibtex

static("paper.tex", "sanitize_bibtex.yaml", "references.bib")
compile_latex("${LATEX_MAIN}.tex", path_info="current_step_info.json")
sanitize_bibtex(
    "references.bib", paths_cites="${LATEX_MAIN}.aux", path_config="sanitize_bibtex.yaml"
)
