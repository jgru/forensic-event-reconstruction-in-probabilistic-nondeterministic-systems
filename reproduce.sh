#!/usr/bin/env bash
# Reproduce the artifact. Tangle the code out of the two notebooks, run it, and
# check that the recorded results come back byte for byte.
#
#   ./reproduce.sh
#
# Exits 0 and prints "REPRODUCTION OK" on success. Any failure aborts with a
# non-zero exit (set -e).
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
  PYTHON=.venv/bin/python
else
  PYTHON="${PYTHON:-python3}"
fi

echo "== toolchain =="
"$PYTHON" -c "import sys, stormpy; print('python ', sys.version.split()[0]); print('stormpy', stormpy.__version__)"
echo

echo "== notebooks: tangle every code block to build/tangled/ and run it, checking the recorded output =="
"$PYTHON" computation/scripts/run_notebook_code.py --tangle build/tangled

echo
echo "== sizes tables: write build/tables/{acme,eps}_case_models_table.tex (wall-clock, not byte-checked) =="
"$PYTHON" computation/scripts/run_benchmarks.py

echo
echo "REPRODUCTION OK"
