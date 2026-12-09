#!/usr/bin/env python3

from stepup.core.api import static
from stepup.report.api import compile_latex, sanitize_bibtex

static("paper.tex", "chapter.tex", "references.bib")
compile_latex("paper.tex")
sanitize_bibtex("references.bib", paths_cites="paper.aux")
