A PDFLaTeX document with three chapters included with `\include`,
of which the third is included from a file read with `\subimport`,
so that its aux file is `sub/ch3.aux`.

The document is built four times:

1. Without `\includeonly`, which writes the aux files of all chapters.
2. With `\includeonly{ch2}`, for which LaTeX reads `ch1.aux` and `sub/ch3.aux`
   but does not write them.
   They remain outputs of the step, so that the cleanup does not remove them.
   The chapter is numbered 2 and its references are resolved, thanks to these aux files.
3. With `\includeonly{ch2}` after a change to `ch2.tex`, so that the step runs again
   with the aux files kept by the previous build.
4. Without `\includeonly` again, which writes the aux files of all chapters.
