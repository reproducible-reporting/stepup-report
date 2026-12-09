A PDFLaTeX document with a label in a chapter included with `\include`.
The label moves to the second page after the first run,
which only changes the aux file of the chapter and not that of the main document,
so LaTeX must run until the aux files of all included files stop changing.
