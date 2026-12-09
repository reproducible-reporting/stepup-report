A PDFLaTeX document that includes files with `\import` and `\subimport` of the `import` package.
The file `chapter/section/generated.tex` is the output of a step defined after `compile_latex()`,
so the build only succeeds when `\subimport` is scanned for dependencies,
with paths relative to the directory of the subimported file.
