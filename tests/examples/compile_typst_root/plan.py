#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import compile_typst

static("lib/macros.typ", "sub/document.typ")
compile_typst("sub/document.typ", path_root=".")
compile_typst("document.typ", "document-workdir.pdf", workdir="sub", path_root="..")
