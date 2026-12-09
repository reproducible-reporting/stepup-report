#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("other.tex", "paper.tex")
compile_latex("other.tex")
compile_latex("paper.tex")
