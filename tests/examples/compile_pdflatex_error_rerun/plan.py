#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("slides.tex", "mystyle.sty")
compile_latex("slides.tex")
