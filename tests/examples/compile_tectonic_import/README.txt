A Tectonic document that includes files with `\import` and `\subimport` of the `import` package.
The subimported file `chapter/section/generated.tex` is the output of a step
defined after `compile_tectonic()`.
Tectonic resolves the commands itself and reports the missing file relative to the main file,
so that the step is deferred until the file is built.
