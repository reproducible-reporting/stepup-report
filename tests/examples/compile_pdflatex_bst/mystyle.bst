% A minimal BibTeX style that only prints the titles.
ENTRY { title } {} {}

FUNCTION {article}
{
  "\bibitem{" cite$ * "}" * write$ newline$
  title write$ newline$
}

FUNCTION {default.type} { article }

READ

FUNCTION {begin.bib}
{ "\begin{thebibliography}{9}" write$ newline$ }

EXECUTE {begin.bib}

ITERATE {call.type$}

FUNCTION {end.bib}
{ newline$ "\end{thebibliography}" write$ newline$ }

EXECUTE {end.bib}
