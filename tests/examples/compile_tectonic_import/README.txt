A Tectonic document that includes files with `\import` and `\subimport` of the `import` package.
Two included files are outputs of optional steps defined after `compile_tectonic()`,
which only run when Tectonic reports the missing file:

- The subimported file `chapter/section/body.tex` reads `table.tex` with `\input`,
  which Tectonic reports relative to the import directory `chapter/section/`.
- The subimported file `chapter/section/generated.tex` is reported by Tectonic
  relative to the main file, because the `import` package passes the full path to `\input`.

The step is deferred twice, once for each missing file.
