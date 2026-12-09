#!/usr/bin/env -S bash -x
source ../example.rc

# The variables in the programs are substituted when the step runs,
# relative to the working directory of the step.
export WRAPPERS=bin
export STEPUP_REPORT_BIBTEX='${ROOT}/bin/bibtex-wrapper'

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
