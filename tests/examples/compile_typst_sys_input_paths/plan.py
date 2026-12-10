#!/usr/bin/env python3
from stepup.core.api import copy, static
from stepup.report.api import compile_typst

static("lib/persons.typ", "sub/document.typ", "persons.json")
copy("persons.json", "data/")
compile_typst("sub/document.typ", path_root=".", sys_input_paths={"persons": "data/persons.json"})
compile_typst(
    "document.typ",
    "document-workdir.pdf",
    workdir="sub",
    path_root="..",
    sys_input_paths={"persons": "../data/persons.json"},
)
