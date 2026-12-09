#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example
sb -w -j 1 & # > current_stdout.txt &
PID=$!

# The first build succeeds and writes the nav file of beamer.
stepup wait
[[ -f slides.nav ]] || exit 1

# An error in the style file fails the step.
sed -i -e 's/\\textbf/\\undefinedcommand/' mystyle.sty
stepup wait -u mystyle.sty
stepup rebuild
stepup wait
stepup graph current_graph

# Fixing the style file reruns the failed step.
sed -i -e 's/\\undefinedcommand/\\textbf/' mystyle.sty
stepup wait -u mystyle.sty
stepup rebuild
stepup join

# Wait for background processes, if any.
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1

# Check files that are expected to be present and/or missing.
[[ -f slides.pdf ]] || exit 1
