#!/usr/bin/env python3

from stepup.core.api import run, static
from stepup.report.api import compile_latex

static("paper.tex", "intro.tex", "smile.pdf")
compile_latex("paper.tex", path_info="current_step_info.json")
run("echo 'Generated chapter.' > generated.tex", out=["generated.tex"], shell=True)
