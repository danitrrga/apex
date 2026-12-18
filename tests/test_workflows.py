#!/usr/bin/env python3
"""The repository's own workflow set (.github/workflows/): ci.yml is the one workflow a pull request runs, it calls checks.yml, and its job
named `All checks` needs every other job of the file, so a branch rule that requires `All checks` gates them all; every `uses:` of every
workflow is pinned to a 40-hex commit (a local `./` workflow or a `docker://...@sha256:` image apart). No YAML library: the workflows are
read as text (job ids are the keys indented two spaces under `jobs:`, `needs` is a flow list on one line).

Seen red on the tree without ci.yml (the first FAIL lines):
  FAIL: .github/workflows/ci.yml exists
  FAIL: ci.yml calls ./.github/workflows/checks.yml: no ci.yml
  FAIL: ci.yml has a job named `All checks`: no ci.yml
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

WF = os.path.join(helpers.ROOT, ".github", "workflows")
s = helpers.Suite()


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def jobs(text):
    """{job id: its block of text} for the top-level `jobs:` mapping."""
    m = re.search(r"^jobs:\n(.*)\Z", text, re.S | re.M)
    body = m.group(1) if m else ""
    parts = re.split(r"^  ([A-Za-z0-9_-]+):\s*$", body, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def judge(text):
    """The problems of a ci.yml text, [] when it is sound."""
    out = []
    if "uses: ./.github/workflows/checks.yml" not in text:
        out.append("ci.yml does not call ./.github/workflows/checks.yml")
    js = jobs(text)
    agg = [k for k, b in js.items() if re.search(r"^    name: All checks\s*$", b, re.M)]
    if len(agg) != 1:
        return out + ["ci.yml has %d job(s) named `All checks`, want 1" % len(agg)]
    needs = re.search(r"^    needs: \[([^\]]*)\]", js[agg[0]], re.M)
    listed = {n.strip() for n in needs.group(1).split(",") if n.strip()} if needs else set()
    missing = sorted(set(js) - {agg[0]} - listed)
    if missing:
        out.append("`All checks` does not need %s" % ", ".join(missing))
    return out


ci_path = os.path.join(WF, "ci.yml")
if not s.ok(".github/workflows/ci.yml exists", os.path.isfile(ci_path)):
    for label in ("ci.yml calls ./.github/workflows/checks.yml", "ci.yml has a job named `All checks`"):
        s.ok(label, False, "no ci.yml")
else:
    ci = read(ci_path)
    js = jobs(ci)
    s.eq("ci.yml: the jobs found", sorted(js), ["all-checks", "gitleaks", "project", "workflow-security"])
    s.eq("ci.yml is sound", judge(ci), [])
    # negative controls: the same text with one job left out of `needs`, and with the call removed, must be refused
    for job in js:
        if job == "all-checks":
            continue
        broken = re.sub(r"(^    needs: \[[^\]]*?)\b%s\b,? ?" % re.escape(job), r"\1", ci, flags=re.M)
        s.ok("negative control: `All checks` not needing %s is refused" % job,
             broken != ci and any("does not need %s" % job in p for p in judge(broken)), repr(judge(broken)))
    s.ok("negative control: a ci.yml that calls no checks.yml is refused", bool(judge(ci.replace("checks.yml", "other.yml"))))
    s.ok("on: has push to master", re.search(r"^  push:\n    branches: \[master\]", ci, re.M) is not None)

# every `uses:` of every workflow
files = sorted(glob.glob(os.path.join(WF, "*.yml")))
s.ok("workflows were found", len(files) >= 2, repr(files))
seen = 0
for f in files:
    for n, line in enumerate(read(f).split("\n"), 1):
        m = re.match(r"\s*(?:- )?uses:\s*(\S+)", line)
        if not m:
            continue
        seen += 1
        ref = m.group(1)
        pinned = (ref.startswith("./") or re.fullmatch(r"docker://\S+@sha256:[0-9a-f]{64}", ref)
                  or re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref))
        s.ok("%s:%d uses is pinned to a commit" % (os.path.basename(f), n), pinned, ref)
s.ok("some `uses:` were looked at", seen > 0)
bad = re.sub(r"@[0-9a-f]{40}", "@v4", "uses: actions/checkout@" + "a" * 40)
s.ok("negative control: a tag ref is not a pin", not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", bad.split()[1]))
s.done()
