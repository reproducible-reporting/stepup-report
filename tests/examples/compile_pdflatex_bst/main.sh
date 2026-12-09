#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example
sb -w -j 1 & # > current_stdout.txt &

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph

# A change of the style must rerun the step.
sed -i -e 's/only prints the titles/prints only the titles/' mystyle.bst
stepup wait -u mystyle.bst
stepup rebuild
stepup join

# Wait for background processes, if any.
wait

# Check files that are expected to be present and/or missing.
[[ -f paper.pdf ]] || exit 1
[[ -f paper.bbl ]] || exit 1
[[ -f paper.blg ]] || exit 1
[[ -f paper.synctex.gz ]] || exit 1
grep -F 'Literate Programming' paper.bbl
