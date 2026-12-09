#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex

static("paper.tex", "ch1.tex", "ch2.tex", "sub/part.tex", "sub/ch3.tex")
compile_latex("paper.tex")
