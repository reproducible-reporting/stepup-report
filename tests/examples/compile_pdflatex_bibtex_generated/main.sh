#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example
sb -w -j 1 & # > current_stdout.txt &

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph
stepup join

# Wait for background processes, if any.
wait

# Check files that are expected to be present and/or missing.
[[ -f paper.pdf ]] || exit 1
[[ -f paper.bbl ]] || exit 1
[[ -f paper-control.bib ]] || exit 1
grep -F '\bibitem{control}' paper.bbl
grep -F '\bibitem{knuth:1984}' paper.bbl
