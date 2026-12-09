#!/usr/bin/env -S bash -x
source ../example.rc

check_build() {
    # All references are resolved, and every chapter has its own number.
    if grep -F 'undefined' paper.log; then exit 1; fi
    grep -F '\newlabel{chap:two}{{2}' ch2.aux
    [[ -f ch1.aux ]] || exit 1
    [[ -f sub/ch3.aux ]] || exit 1
}

# Build without \includeonly.
cp paper_full.tex paper.tex
cp ch2_v1.tex ch2.tex
sb -w -j 1 & # > current_stdout1.txt &
PID=$!
stepup wait
stepup graph current_graph1
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
check_build
grep -F '\newlabel{chap:one}{{1}' ch1.aux
grep -F '\newlabel{chap:three}{{3}' sub/ch3.aux
cp ch1.aux saved_ch1.aux
cp sub/ch3.aux saved_ch3.aux

# Build with \includeonly{ch2}.
cp paper_only.tex paper.tex
sb -w -j 1 & # > current_stdout2.txt &
PID=$!
stepup wait
stepup graph current_graph2
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
check_build
cmp ch1.aux saved_ch1.aux
cmp sub/ch3.aux saved_ch3.aux

# Build with \includeonly{ch2} after a change to the included chapter.
cp ch2_v2.tex ch2.tex
sb -w -j 1 & # > current_stdout3.txt &
PID=$!
stepup wait
stepup graph current_graph3
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
check_build
cmp ch1.aux saved_ch1.aux
cmp sub/ch3.aux saved_ch3.aux

# Build without \includeonly again.
cp paper_full.tex paper.tex
sb -w -j 1 & # > current_stdout4.txt &
PID=$!
stepup wait
stepup graph current_graph4
stepup join
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1
check_build
grep -F 'Output written on paper.pdf (3 pages' paper.log
