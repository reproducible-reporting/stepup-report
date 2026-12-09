#!/usr/bin/env python3
from stepup.core.api import run, static
from stepup.report.api import diff_latex

static("old.tex", "new.tex", "latexdiff-wrapper.sh")
diff_latex("old.tex", "new.tex", "diff.tex")
run(
    "cp latexdiff-wrapper.sh latexdiff-wrapper", inp="latexdiff-wrapper.sh", out="latexdiff-wrapper"
)
