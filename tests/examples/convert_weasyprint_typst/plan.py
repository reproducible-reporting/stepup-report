#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import compile_typst, convert_weasyprint

static("doc.typ")
compile_typst("doc.typ", "doc.html")
convert_weasyprint("doc.html")
