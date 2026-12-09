#!/usr/bin/env bash
echo "Running the latexdiff wrapper." >&2
exec latexdiff "$@"
