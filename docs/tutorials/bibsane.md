---
description: >-
  Clean up a BibTeX file with sanitize_bibtex(),
  which reports unused entries and missing citations, normalizes fields and handles duplicates.
---

<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Sanitizing BibTeX Files

StepUp Report can clean up BibTeX files to fix issues
that would otherwise be difficult to spot or require tedious manual edits.
The cleanup must always be performed after building the LaTeX document,
to be able to identify unused entries.

The following is a minimal example of the commands in a `plan.py` file that will clean up a BibTeX file:

```python
from stepup.core.api import static
from stepup.report.api import compile_latex, sanitize_bibtex

static("paper.tex", "references.bib")
compile_latex("paper.tex")
sanitize_bibtex("references.bib", path_aux="paper.aux")
```

The [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex] function will read the `.bib` file,
and when provided with the corresponding `.aux` file,
it will identify which entries were actually cited in the LaTeX document.
It will then report the unused entries, which it keeps, and the missing citations,
clean up the `.bib` file by fixing common formatting issues,
and check for missing or malformed fields.
When the document contains `\nocite{*}`, every entry counts as cited.
The control citations that REVTeX and achemso write to the `.aux` file are ignored,
because they refer to entries in a database that these templates generate.
The setting `ignored_citations` lists them,
and can be changed in the configuration file for other templates with such citations.

Every field value in the cleaned-up file is written in braces,
except for the month abbreviations `jan` to `dec`,
which BibTeX styles define as macros, e.g. `month = jan`.
A month written as `{jan}` also becomes `month = jan`,
because BibTeX would otherwise print "jan" literally.
Other macros, e.g. `journal = jcp`, are not supported and are reported as an error,
because `sr-sanitize-bibtex` cannot expand them.
Write their values in braces instead, e.g. `journal = {J. Chem. Phys.}`.
A field that appears twice in one entry is also reported as an error,
even when both values are the same or the names differ only in case, e.g. `doi` and `DOI`,
because such a repetition is usually a mistake, and only you can tell which value is right.

`sr-sanitize-bibtex` treats the BibTeX file as a table of entries,
so it drops everything else from the cleaned-up file:
text and `%` comment lines outside entries, `%` comment lines between fields,
and `@comment` blocks, such as the metadata that JabRef writes.
A concatenation with `#` of values in braces or quotes is written as one value in braces.
What it cannot represent is reported as an error:
`@string` and `@preamble` entries, macros other than the months,
and an `@` in a `%` comment line or an `@comment` block,
which BibTeX reads as the start of an entry, while biber ignores it.
A `crossref` field is also rejected,
because each entry must be complete without the entry it refers to.
Copy the fields it inherits into the entry instead.
Field values follow the rules of BibTeX:
every brace counts, also when it is escaped as `\{` or `\}`,
and a double quote outside braces ends a quoted value, also when it is escaped as `\"`.
Write such a double quote in braces instead, e.g. `title = "A {\"o}"`.

The `sanitize_bibtex()` function also accepts a `path_config` argument
to specify a YAML configuration file for `sr-sanitize-bibtex`,
i.e. the script that actually implements the cleanup.
(Without configuration file, a minimal cleanup is performed.)
For example, you can create a `bibsane.yml` file with the following content
to enable more checks and cleanups:

```yaml
drop_entry_types: ["control"]
normalize_doi: true
duplicate_key: merge  # other options: fail or ignore
duplicate_doi: merge  # other options: fail or ignore
normalize_whitespace: true
fix_page_double_hyphen: true
# PyISO4 can be used to abbreviate journal names.
abbreviate_journals: true
custom_abbreviations:
    CRAZY J0rnAL: Crazy J.
check_names: true  # report names with too many commas, also implied by sort
normalize_names: true  # write names as von Last, Jr, First, also implies check_names
sort: true  # sort by year, then by first author, then by title
citation_policies:
  article:
    author: must
    journal: must
    number: may
    pages: must
    title: must
    volume: must
    year: must
    doi: must
  book:
    author: must
    title: must
    publisher: must
    year: must
    month: must
    isbn: must
  misc.url:
    title: must
    url: must
    urldate: must
  misc.dataset:
    author: must
    title: must
    year: must
    doi: must
    urldate: must
    publisher: must
```

Everything above `citation_policies` consists of global settings.
See [`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig]
for a full list of available settings.

Under `citation_policies` you can specify which keys are expected and allowed for each entry type.
The `misc` entry type is a catchall for diverse citations,
so you can specify subtypes like `misc.url` and `misc.dataset`.
In your BibTeX file, you can identify the subtype by adding a `bibsane` field.
For example:

```bibtex
@misc{doe2025,
 author = {John Doe},
 bibsane = {misc.dataset},
 doi = {10.5281/zenodo.0123456},
 publisher = {Zenodo},
 title = {Some data set, Version 1},
 urldate = {2025-02-12},
 year = {2025}
}
```
