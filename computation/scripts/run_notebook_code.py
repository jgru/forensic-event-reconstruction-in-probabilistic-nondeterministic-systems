#!/usr/bin/env python3
"""Emacs-free tangle-and-check for the literate org notebooks.

Each notebook is a set of named `#+begin_src sh` blocks whose `<<'PY' ... PY`
heredoc holds the actual Python, plus a `<<plain-storm-helper>>` noweb helper.
This script tangles every runnable block: it extracts the Python, expands the
noweb reference, runs it with this interpreter, and diffs the fresh stdout
against the block's recorded `#+RESULTS:` byte for byte. It also checks every
LaTeX table a block writes (for example ../build/tables/acme_case_table.tex): the
file is deleted before the run, so a stale copy from an earlier run cannot pass,
and afterwards it must exist and equal, byte for byte, the fragment recorded at
the end of that block's `#+RESULTS:` (each table block prints the fragment it
writes). The committed notebook is therefore the reference for the tables too.

    python3 computation/scripts/run_notebook_code.py               # tangle in memory, run, diff
    python3 computation/scripts/run_notebook_code.py --tangle DIR   # also write the tangled .py files
                                                        # under DIR/<notebook>/<block>.py and
                                                        # run those (inspectable reproduction)

Exits 0 with "notebooks: N/N byte-identical" on success, otherwise non-zero and
lists the first differing block. No Emacs or org-babel needed: the notebooks
stay the source of truth, and this just re-runs them headlessly.
"""
import re
import subprocess
import sys
from pathlib import Path

# This script lives in computation/scripts/; the notebooks sit one level up in
# computation/, and their code assumes that directory as CWD (../models/*, ../.venv).
# HERE is therefore the notebook dir, not this file's dir.
HERE = Path(__file__).resolve().parent.parent
NOTEBOOKS = ["eps.org", "acme.org"]
HELPER = "plain-storm-helper"


def parse_src_blocks(text):
    """name -> raw body between #+begin_src and #+end_src."""
    return dict(
        re.findall(r"#\+name: (\S+)\n#\+begin_src[^\n]*\n(.*?)#\+end_src", text, re.S)
    )


def recorded_results(text, name):
    """The recorded output for `name`, normalized to plain text, or None."""
    m = re.search(
        rf"#\+RESULTS: {re.escape(name)}\n"
        r"(#\+begin_example\n.*?#\+end_example|(?:: [^\n]*\n?)+)",
        text,
        re.S,
    )
    if not m:
        return None
    body = m.group(1)
    if body.startswith("#+begin_example"):
        return body[len("#+begin_example\n"):-len("#+end_example")]
    out = []
    for line in body.split("\n"):
        if line.startswith(": "):
            out.append(line[2:])
        elif line == ":":
            out.append("")
        elif line == "":
            continue
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def tangle(body, helper_body):
    """Extract the heredoc Python from an sh block and expand the noweb helper."""
    inner = body.split("<<'PY'\n", 1)[1].rsplit("PY\n", 1)[0]
    return inner.replace("<<" + HELPER + ">>", helper_body.rstrip("\n"))


def generated_tex(block_body):
    """Paths (relative to the notebook dir) of the LaTeX tables a block writes, if any.
    The tables land under ../build/tables/; this matches any ../*.tex the block opens."""
    return sorted(set(re.findall(r'open\(\s*"(\.\./[^"]+\.tex)"', block_body)))


def run_block(src, tangle_path):
    """Run the tangled Python (from a file if tangle_path given, else via stdin),
    always with the notebook dir as CWD so ../models/ and ../.venv paths resolve."""
    if tangle_path is not None:
        tangle_path.parent.mkdir(parents=True, exist_ok=True)
        tangle_path.write_text(src)
        cmd = [sys.executable, str(tangle_path)]
        return subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    return subprocess.run([sys.executable, "-"], input=src, cwd=HERE,
                          capture_output=True, text=True)


def main():
    tangle_dir = None
    if "--tangle" in sys.argv:
        i = sys.argv.index("--tangle")
        tangle_dir = Path(sys.argv[i + 1]).resolve()

    total = 0
    tables = 0
    failures = []
    for nb in NOTEBOOKS:
        text = (HERE / nb).read_text()
        blocks = parse_src_blocks(text)
        helper = blocks.get(HELPER)
        if helper is None:
            failures.append(f"{nb}: missing noweb helper block '{HELPER}'")
            continue

        # remove every table a block writes, so only this run's output can be checked
        for body in blocks.values():
            for p in generated_tex(body):
                (HERE / p).unlink(missing_ok=True)

        for name, body in blocks.items():
            if name == HELPER:
                continue
            want = recorded_results(text, name)
            if want is None:
                continue  # block without recorded results -> not gated
            total += 1
            src = tangle(body, helper)
            path = (tangle_dir / Path(nb).stem / f"{name}.py") if tangle_dir else None
            proc = run_block(src, path)
            if proc.returncode != 0:
                failures.append(f"{nb} [{name}]: block errored:\n{proc.stderr[-800:]}")
                continue
            if proc.stdout.rstrip("\n") != want.rstrip("\n"):
                failures.append(
                    f"{nb} [{name}]: results differ.\n"
                    f"--- recorded ---\n{want}\n--- fresh ---\n{proc.stdout}"
                )
            # each written table must be the fragment recorded in this block's results
            for p in generated_tex(body):
                if not (HERE / p).exists():
                    failures.append(f"{nb} [{name}]: did not write {p}")
                    continue
                written = (HERE / p).read_text()
                if not written or not want.endswith(written):
                    failures.append(
                        f"{nb} [{name}]: {p} is NOT byte-identical to the recorded fragment")
                else:
                    tables += 1

    if failures:
        print("NOTEBOOK GATE FAILED:\n")
        print("\n\n".join(failures[:5]))
        sys.exit(1)
    where = f" (tangled to {tangle_dir})" if tangle_dir else ""
    print(f"notebooks: {total}/{total} byte-identical, {tables} tables match the recorded fragments{where}")


if __name__ == "__main__":
    main()
