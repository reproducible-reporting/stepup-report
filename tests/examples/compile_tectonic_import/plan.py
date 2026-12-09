#!/usr/bin/env python3

from stepup.core.api import run, static
from stepup.report.api import compile_tectonic

static("paper.tex", "chapter/intro.tex", "chapter/smile.pdf", "chapter/section/body.tex")
compile_tectonic("paper.tex", keep_deps=True, path_info="current_step_info.json")
run(
    "echo 'Generated text.' > chapter/section/generated.tex",
    out=["chapter/section/generated.tex"],
    shell=True,
    optional=True,
)
run(
    "echo 'Generated table.' > chapter/section/table.tex",
    out=["chapter/section/table.tex"],
    shell=True,
    optional=True,
)
