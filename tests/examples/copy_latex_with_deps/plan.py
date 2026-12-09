#!/usr/bin/env python3
from stepup.core.api import copy, static
from stepup.report.latex_deps import scan_latex_deps

static("doc.tex", "snippet.tex", "first.dat", "second.dat")
for path in scan_latex_deps("doc.tex").inp:
    copy(path, "dest/")
