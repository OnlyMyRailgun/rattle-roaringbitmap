#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Check src/lib.rt against the prebuilt Rattle release used by rattle-run.

The runner builds executables. A library instead ends with the typing step.
Reuse its dependency lists and checked logic to keep the two roots in sync.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def toolchain_home():
    if os.getenv("RATTLE_HOME"):
        return Path(os.environ["RATTLE_HOME"]).resolve()
    runner = shutil.which("rattle-run")
    if not runner:
        raise SystemExit("Set RATTLE_HOME or put the bundle's rattle-run on PATH.")
    return Path(runner).resolve().parents[1]


def options(args, flag):
    pairs = []
    for i, arg in enumerate(args):
        if arg == flag:
            pairs.extend((flag, args[i + 1]))
    return pairs


def check(work):
    project = Path(__file__).resolve().parents[1]
    home = toolchain_home()
    tools = home / "toolchain"
    steps = tools / "steps"
    if not (steps / "theorem.args").is_file():
        raise SystemExit(f"Missing {steps}/theorem.args. See README.md for the bundle version.")

    name = "rattle_roaringbitmap"
    src = project / "src/lib.rt"
    args = (steps / "theorem.args").read_text().splitlines()
    bodies = (steps / "bodies.args").read_text().splitlines()
    interfaces = options(args, "--interface")
    contracts = options(args, "--contracts")
    logic = (options(args, "--logic-hashes") + options(args, "--logic")
             + options(args, "--checked-logic"))
    sources = []
    for folder, flag in [("specs", "--spec"), ("proofs", "--antt")]:
        base = project / folder
        for path in sorted(base.rglob("*.antt")):
            sources.extend([flag, f"{path.relative_to(base)}={path}"])

    def run(step, suffix, *inputs):
        dest = work / (name + suffix)
        print(f"Checking {name} ({step})", flush=True)
        command = [
            home / "bin/rattle", step, "--crate-name", name,
            "--threads", os.getenv("THREADS", "3"), "--output", dest, *inputs,
        ]
        result = subprocess.run(command, cwd=tools / "root")
        if result.returncode:
            raise SystemExit(result.returncode)
        return dest

    run("interface", ".rti", *interfaces, src)
    run("bodies", ".rtb", *interfaces, *options(bodies, "--codegen-interface"), src)
    theorem = run("theorem", ".theorem", *logic, *interfaces, *contracts,
                  *sources, "--untracked", src)
    run("typing", ".typing", *logic, *contracts, theorem)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
