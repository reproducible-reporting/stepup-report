#!/usr/bin/env python3

from stepup.core.api import run, static
from stepup.report.api import compile_latex

static("paper.tex", "chapter/intro.tex", "chapter/smile.pdf", "chapter/section/body.tex")
compile_latex("paper.tex", path_info="current_step_info.json")
run(
    "echo 'Generated text.' > chapter/section/generated.tex",
    out=["chapter/section/generated.tex"],
    shell=True,
)
