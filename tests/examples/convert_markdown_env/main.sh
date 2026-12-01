#!/usr/bin/env -S bash -x
source ../example.rc

# Run the example
if [[ "${OSTYPE}" == msys* || "${OSTYPE}" == cygwin* ]]; then SEP=";"; else SEP=":"; fi
export STEPUP_REPORT_MARKDOWN_CSS="common/demo.css${SEP}common/page.css"
sb -w -j 1 & # > current_stdout.txt &
PID=$!

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph
stepup join

# Wait for background processes, if any.
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1

# Check files that are expected to be present and/or missing.
[[ -f plan.py ]] || exit 1
[[ -f source/demo.md ]] || exit 1
[[ -f source/demo.html ]] || exit 1
[[ -f source/plain.html ]] || exit 1
grep -qF '<link rel="stylesheet" href="../common/demo.css" />' source/demo.html
grep -qF '<link rel="stylesheet" href="../common/page.css" />' source/demo.html
if grep -qF '<link rel="stylesheet"' source/plain.html; then exit 1; fi
