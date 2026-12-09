A PDFLaTeX document that refers to a label in another document with the `xr` package.
The aux file of the other document, which another step builds, is an input of the step,
unlike the aux files of the sources included with `\include`.
After a change to the other document, the label moves to section 2,
and the step that compiles `paper.tex` runs again.
