#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import sanitize_bibtex

static("references.bib", "paper.aux", "sanitize_bibtex.yaml")
sanitize_bibtex(
    "references.bib", fix=True, paths_cites="paper.aux", path_config="sanitize_bibtex.yaml"
)
