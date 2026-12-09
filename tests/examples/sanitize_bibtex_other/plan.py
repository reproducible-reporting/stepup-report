#!/usr/bin/env python3
from stepup.core.api import copy, static
from stepup.report.api import sanitize_bibtex

static("references.bib", "paper.aux", "sanitize_bibtex.yaml")
sanitize_bibtex(
    "references.bib", "cleaned.bib", paths_cites="paper.aux", path_config="sanitize_bibtex.yaml"
)
copy("cleaned.bib", "copy.bib")
