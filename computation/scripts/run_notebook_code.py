#!/usr/bin/env python3
"""Runs the code blocks of the org notebooks without Emacs.

Extracts the Python heredoc from each named sh block, expands the
<<plain-storm-helper>> noweb reference, runs it and compares stdout with the
block's #+RESULTS: byte for byte. LaTeX tables a block writes are deleted
first and must afterwards match the end of the recorded results.

    python3 computation/scripts/run_notebook_code.py
    python3 computation/scripts/run_notebook_code.py --tangle DIR

With --tangle the blocks are written to DIR/<notebook>/<block>.py and run
from there. Exits non-zero if any block differs.
"""
import re
import subprocess
import sys
from pathlib import Path

# Notebook directory (computation/), used as CWD for the blocks
HERE = Path(__file__).resolve().parent.parent
NOTEBOOKS = ["eps.org", "acme.org"]
HELPER = "plain-storm-helper"


def parse_src_blocks(text):
    """Maps block names to the text between #+begin_src and #+end_src."""
    return dict(
        re.findall(r"#\+name: (\S+)\n#\+begin_src[^\n]*\n(.*?)#\+end_src", text, re.S)
    )


def recorded_results(text, name):
    """Returns the recorded output of a block as plain text, or None."""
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
    """Extracts the heredoc Python from an sh block and expands the helper."""
    inner = body.split("<<'PY'\n", 1)[1].rsplit("PY\n", 1)[0]
    return inner.replace("<<" + HELPER + ">>", helper_body.rstrip("\n"))


def generated_tex(block_body):
    """Returns the ../*.tex paths a block opens, relative to the notebook dir."""
    return sorted(set(re.findall(r'open\(\s*"(\.\./[^"]+\.tex)"', block_body)))


def run_block(src, tangle_path):
    """Runs the tangled code from tangle_path if given, else via stdin."""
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

        # Remove old tables so stale files cannot pass
        for body in blocks.values():
            for p in generated_tex(body):
                (HERE / p).unlink(missing_ok=True)

        for name, body in blocks.items():
            if name == HELPER:
                continue
            want = recorded_results(text, name)
            if want is None:
                continue  # no recorded results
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
            # Written tables must match the end of the recorded results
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
