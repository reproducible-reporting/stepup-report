#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import flatten_latex

static("sub/other.tex", "article_structured.tex", "part1.tex", "part2.tex", "part3.txt")
flatten_latex("article_structured.tex", "article.tex", path_info="current_step_info.json")
