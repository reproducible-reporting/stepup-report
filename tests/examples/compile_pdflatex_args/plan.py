#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("paper.tex", "references.bib")
compile_latex("paper.tex", latex_args="-synctex=1 -halt-on-error")
