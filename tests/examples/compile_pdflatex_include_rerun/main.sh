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
[[ -f paper.log ]] || exit 1
[[ -f chapter.aux ]] || exit 1

# The label is on the second page,
# and LaTeX ran until the aux file of the chapter stopped changing.
grep -F '\newlabel{target}{{A long section number}{2}' chapter.aux
if grep -F 'Rerun to get cross-references right' paper.log; then exit 1; fi
