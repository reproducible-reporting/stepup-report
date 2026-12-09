#!/usr/bin/env -S bash -x
source ../example.rc

# The wrapper for BibTeX comes from the variable, relative to the working directory of the step.
export STEPUP_REPORT_BIBTEX=./bin/bibtex-wrapper

# Run the example
sb -w -j 1 & # > current_stdout.txt &

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph
stepup join

# Wait for background processes, if any.
wait

# Check files that are expected to be present and/or missing.
[[ -f plan.py ]] || exit 1
[[ -f sub/paper.pdf ]] || exit 1
[[ -f sub/paper.bbl ]] || exit 1
