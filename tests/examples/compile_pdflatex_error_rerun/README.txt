A beamer document with a local style file,
which `compile_latex()` only finds in the `.fls` file of LaTeX.
After a successful build, an error in the style file fails the step.
LaTeX then reads the nav file of the earlier build before the error,
without writing it again, but it does not become an input of the step,
which would hide the error.
The style file does become an input of the failed step,
so fixing it reruns the step.
