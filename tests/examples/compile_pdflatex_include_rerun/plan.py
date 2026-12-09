#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("paper.tex", "chapter.tex")
compile_latex("paper.tex")
