#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example
cp chapter1.tex chapter.tex
sb -w -j 1 & # > current_stdout.txt &

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph

# Cite a reference that was unused, which only changes the aux file of the chapter.
cp chapter2.tex chapter.tex
stepup wait -u chapter.tex
stepup rebuild
stepup join

# Wait for background processes, if any.
wait

# Check files that are expected to be present and/or missing.
[[ -f paper.pdf ]] || exit 1
[[ -f chapter.aux ]] || exit 1
grep -Fx '\citation{dijkstra:1968}' chapter.aux
