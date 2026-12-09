#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example with the first version of the imported style sheet.
cp sub/b1.css sub/b.css
sb -w -j 1 & # > current_stdout.txt &

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph1
cp doc.pdf doc1.pdf

# Change the style sheet imported by another style sheet, which is not named in the HTML file.
cp sub/b2.css sub/b.css
stepup wait -u sub/b.css
stepup rebuild
stepup wait
stepup graph current_graph2
stepup join

# Wait for background processes, if any.
wait

# Check files that are expected to be present and/or missing.
[[ -f doc.pdf ]] || exit 1
[[ -f doc1.pdf ]] || exit 1
# The PDF was rebuilt with the new style sheet.
if cmp -s doc.pdf doc1.pdf; then exit 1; fi
