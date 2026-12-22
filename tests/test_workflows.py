#!/usr/bin/env python3
"""The repository's own workflow set (.github/workflows/): ci.yml is the one workflow a pull request runs, it calls checks.yml, and its job
named `All checks` needs every other job of the file, runs `if: always()` and fails unless every needed job succeeded (a skipped one
included), so a branch rule that requires `All checks` gates them all; the new-commits gitleaks scan ignores inline `gitleaks:allow`
(they sit in the PR's own lines) and reads every file as text; every `uses:` of every workflow (*.yml and *.yaml) is pinned to a 40-hex commit (a local `./` workflow
or a `docker://...@sha256:` image apart). No YAML library: the workflows are read as text (job ids are the keys indented two spaces
under `jobs:`, `needs` is a flow list on one line, a commented line counts for nothing).

Seen red on the tree without ci.yml (the first FAIL lines):
  FAIL: .github/workflows/ci.yml exists
  FAIL: ci.yml calls ./.github/workflows/checks.yml: no ci.yml
  FAIL: ci.yml has a job named `All checks`: no ci.yml
Seen red on the first ci.yml (7048280), for the two checks added after review:
  FAIL: ci.yml is sound: got ['the new-commits gitleaks scan does not pass --ignore-gitleaks-allow', '`All checks` lets a skipped job pass'], want []
The other added checks are negative controls on mutated text.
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


def live(text):
    """The text without its comment-only lines."""
    return "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("#"))


def jobs(text):
    """{job id: its block of text} for the top-level `jobs:` mapping; a job header may carry a trailing comment."""
    m = re.search(r"^jobs:\n(.*)\Z", text, re.S | re.M)
    body = m.group(1) if m else ""
    parts = re.split(r"^  ([A-Za-z0-9_-]+):[ \t]*(?:#.*)?$", body, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def judge(text):
    """The problems of a ci.yml text, [] when it is sound."""
    out = []
    code = live(text)
    if re.search(r"^  pull_request:", code, re.M) is None:
        out.append("ci.yml has no uncommented `pull_request:` trigger")
    if re.search(r"^    uses: \./\.github/workflows/checks\.yml(\s|$)", code, re.M) is None:
        out.append("ci.yml does not call ./.github/workflows/checks.yml")
    scan = [l for l in code.split("\n") if "--log-opts" in l]
    if len(scan) != 1 or "--ignore-gitleaks-allow" not in scan[0]:
        out.append("the new-commits gitleaks scan does not pass --ignore-gitleaks-allow")
    if len(scan) != 1 or '--log-opts="--text $range"' not in scan[0]:
        out.append("the new-commits gitleaks scan does not pass --text")
    js = jobs(code)
    agg = [k for k, b in js.items() if re.search(r"^    name: All checks\s*$", b, re.M)]
    if len(agg) != 1:
        return out + ["ci.yml has %d job(s) named `All checks`, want 1" % len(agg)]
    block = js[agg[0]]
    needs = re.search(r"^    needs: \[([^\]]*)\]", block, re.M)
    listed = {n.strip() for n in needs.group(1).split(",") if n.strip()} if needs else set()
    missing = sorted(set(js) - {agg[0]} - listed)
    if missing:
        out.append("`All checks` does not need %s" % ", ".join(missing))
    if re.search(r"^    if: always\(\)\s*$", block, re.M) is None:
        out.append("`All checks` does not run `if: always()`")
    if "contains(needs.*.result, 'skipped')" not in block:
        out.append("`All checks` lets a skipped job pass")
    return out


PIN = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)")


def unpinned(text):
    """[(line number, ref)] of every `uses:` of a workflow text that is not pinned to a commit."""
    bad, seen = [], 0
    for n, line in enumerate(text.split("\n"), 1):
        m = PIN.match(line)
        if not m:
            continue
        seen += 1
        ref = m.group(1)
        if not (ref.startswith("./") or re.fullmatch(r"docker://\S+@sha256:[0-9a-f]{64}", ref)
                or re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref)):
            bad.append((n, ref))
    return bad, seen


ci_path = os.path.join(WF, "ci.yml")
if not s.ok(".github/workflows/ci.yml exists", os.path.isfile(ci_path)):
    for label in ("ci.yml calls ./.github/workflows/checks.yml", "ci.yml has a job named `All checks`"):
        s.ok(label, False, "no ci.yml")
else:
    ci = read(ci_path)
    js = jobs(ci)
    s.eq("ci.yml: the jobs found", sorted(js), ["all-checks", "gitleaks", "project", "workflow-security"])
    s.eq("ci.yml is sound", judge(ci), [])

    def refused(label, mutated, want):
        """A mutated ci.yml must differ from ci.yml and be refused with a problem naming `want`."""
        probs = judge(mutated)
        s.ok("negative control: %s is refused" % label, mutated != ci and any(want in p for p in probs), repr(probs))

    for job in js:
        if job == "all-checks":
            continue
        refused("`All checks` not needing %s" % job,
                re.sub(r"(^    needs: \[[^\]]*?)\b%s\b,? ?" % re.escape(job), r"\1", ci, flags=re.M), "does not need %s" % job)
    refused("a ci.yml that calls no checks.yml", ci.replace("checks.yml", "other.yml"), "does not call")
    refused("a ci.yml whose checks.yml call is commented out",
            ci.replace("    uses: ./.github/workflows/checks.yml", "    # uses: ./.github/workflows/checks.yml"), "does not call")
    refused("a ci.yml whose pull_request trigger is commented out", ci.replace("\n  pull_request:", "\n  # pull_request:"), "pull_request")
    refused("an `All checks` without `if: always()`", ci.replace("    if: always()\n", ""), "always()")
    refused("`All checks` that lets a skipped job pass", ci.replace("contains(needs.*.result, 'skipped')", "contains(needs.*.result, 'nothing')"), "skipped")
    refused("the new-commits gitleaks scan without --ignore-gitleaks-allow",
            ci.replace(" --ignore-gitleaks-allow", ""), "--ignore-gitleaks-allow")
    refused("the new-commits gitleaks scan without --text", ci.replace('"--text $range"', '"$range"'), "--text")
    # a job header with a trailing comment is a job (D): found by jobs(), and left out of `needs` it is refused
    s.eq("a job header with a trailing comment is still a job", sorted(jobs("jobs:\n  extra: # new\n    name: x\n")), ["extra"])
    refused("a job `extra: # new` left out of `needs`", ci.rstrip("\n") + "\n\n  extra: # new\n    runs-on: ubuntu-latest\n", "does not need extra")
    s.ok("on: has push to master", re.search(r"^  push:\n    branches: \[master\]", ci, re.M) is not None)

# every `uses:` of every workflow
files = sorted(glob.glob(os.path.join(WF, "*.yml")) + glob.glob(os.path.join(WF, "*.yaml")))
s.ok("workflows were found", len(files) >= 2, repr(files))
seen = 0
for f in files:
    bad, n = unpinned(read(f))
    seen += n
    s.eq("%s: every `uses:` is pinned to a commit (%d looked at)" % (os.path.basename(f), n), bad, [])
s.ok("some `uses:` were looked at", seen > 0)
# negative controls: mutated text through the same helper
pinned = "      - uses: actions/checkout@" + "a" * 40 + " # v4\n"
s.eq("a pinned list item passes", unpinned(pinned), ([], 1))
s.eq("negative control: a tag ref is not a pin", unpinned(pinned.replace("a" * 40, "v4"))[0], [(1, "actions/checkout@v4")])
s.eq("negative control: a branch ref is not a pin", unpinned("    uses: actions/checkout@main\n")[0], [(1, "actions/checkout@main")])
s.eq("negative control: a docker:// ref without a digest is not a pin",
     unpinned("        uses: docker://rhysd/actionlint:1.7.12\n")[0], [(1, "docker://rhysd/actionlint:1.7.12")])
s.eq("a docker:// ref with a digest is a pin", unpinned("        uses: docker://rhysd/actionlint:1.7.12@sha256:" + "b" * 64 + "\n")[0], [])
s.eq("a local workflow is not an unpinned ref", unpinned("    uses: ./.github/workflows/checks.yml\n"), ([], 1))
s.done()
