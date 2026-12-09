#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import compile_typst

static("template.typ")
compile_typst("template.typ", "alice.pdf", sys_inputs={"name": "Alic", "age": 29})
compile_typst("template.typ", "bob.pdf", sys_inputs={"name": "Bob", "age": 31})
compile_typst("template.typ", "charlie.pdf", sys_inputs={"name": "Charlie", "age": 27})
