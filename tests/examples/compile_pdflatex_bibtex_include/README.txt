A PDFLaTeX document with BibTeX, whose citations are all in a chapter included with `\include`.
LaTeX writes these citations to the aux file of the chapter, which the main aux file loads,
so `sanitize_bibtex()` reads both and depends on both.
When the chapter cites another reference, only the aux file of the chapter changes,
and `sanitize_bibtex()` runs again.
