#!/usr/bin/env bash
# Reproduce the artifacts.
#
#   ./reproduce.sh           tangle both notebooks, run every code block, and check the
#                            recorded results
#   ./reproduce.sh --smoke   fast check only: report the toolchain and run one
#                            epsilon-program query. Prints "SMOKE OK"
#
# On failure abort with a non-zero exit
set -euo pipefail
cd "$(dirname "$0")"

# An explicit PYTHON=... wins; otherwise prefer the project venv, then python3.
if [ -z "${PYTHON:-}" ]; then
  if [ -x .venv/bin/python ]; then
    PYTHON=.venv/bin/python
  else
    PYTHON=python3
  fi
fi

echo "== toolchain =="
"$PYTHON" -c "import sys, stormpy; print('python ', sys.version.split()[0]); print('stormpy', stormpy.__version__)"
echo

if [ "${1:-}" = "--smoke" ]; then
  echo "== smoke: build the epsilon-program and run one query =="
  "$PYTHON" - <<'PY'
from fractions import Fraction
import stormpy

stormpy.set_loglevel_error()
program = stormpy.parse_prism_program("models/eps.prism")
props = {p.name: p for p in stormpy.parse_properties_for_prism_program(
    open("models/eps.props").read(), program)}
env = stormpy.Environment()
env.solver_environment.minmax_solver_environment.method = stormpy.MinMaxMethod.policy_iteration
mapping = stormpy.SymbolicModelDescription(program).parse_constant_definitions("w=1,eps=1/1000,phi=1/2")
model = stormpy.build_sparse_exact_model(program.define_constants(mapping), properties=None)
assert model.labeling.get_states("deadlock").number_of_set_bits() == 0
result = stormpy.model_checking(model, props["obsC_max"], environment=env)
value = Fraction(str(result.at(model.initial_states[0])))
assert value == Fraction(999, 1000), f"unexpected obsC_max: {value}"
print(f"eps obsC_max (w=1,eps=1/1000,phi=1/2) = {value}  (expected 999/1000)")
PY
  echo
  echo "SMOKE OK"
  exit 0
fi

echo "== unit tests: every boundary case of the LR assembly (calc_lr_interval.py) =="
"$PYTHON" computation/scripts/test_calc_lr_interval.py
echo

echo "== notebooks: tangle every code block to build/tangled/ and run it, checking the recorded output =="
"$PYTHON" computation/scripts/run_notebook_code.py --tangle build/tangled
echo
echo "== sizes tables: write build/tables/{acme,eps}_case_models_table.tex (wall-clock, not byte-checked) =="
"$PYTHON" computation/scripts/run_benchmark_on_models.py
echo
echo "REPRODUCTION OK"
