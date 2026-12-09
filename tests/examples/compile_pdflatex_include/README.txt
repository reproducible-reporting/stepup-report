A PDFLaTeX document whose chapters are included with `\include`.
The chapter `generated.tex` is the output of a step defined after `compile_latex()`,
so the build only succeeds with this chapter when `\include` is scanned for dependencies.
The figure in `intro.tex` is found by scanning the included file.
