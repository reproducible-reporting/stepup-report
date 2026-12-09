#!/usr/bin/env -S bash -x
source ../example.rc

# Build with the label in section 1 of the other document.
cp other_v1.tex other.tex
sb -w -j 1 & # > current_stdout1.txt &
PID=$!
stepup wait
stepup graph current_graph1
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
if grep -F 'undefined' paper.log; then exit 1; fi

# Build with the label in section 2 of the other document.
cp other_v2.tex other.tex
sb -w -j 1 & # > current_stdout2.txt &
PID=$!
stepup wait
stepup graph current_graph2
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
grep -F '\newlabel{sec:other}{{2}' other.aux
if grep -F 'undefined' paper.log; then exit 1; fi
