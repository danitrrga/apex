#!/usr/bin/env python3
"""The repository's own workflow set (.github/workflows/): ci.yml is the one workflow a pull request runs, it calls checks.yml, and its job
named `All checks` needs every other job of the file, runs `if: always()` and fails unless every needed job succeeded (a skipped one
included), so a branch rule that requires `All checks` gates them all; the new-commits gitleaks scan ignores inline `gitleaks:allow`
(they sit in the PR's own lines); both gitleaks scans read every file as text and what a merge commit adds, and fail when git fails inside
gitleaks, and a base git does not know stops the first; every `uses:` of every workflow (*.yml and *.yaml) is pinned to a 40-hex commit (a local `./` workflow
or a `docker://...@sha256:` image apart). No YAML library: the workflows are read as text (job ids are the keys indented two spaces
under `jobs:`, `needs` is a flow list on one line, a commented line counts for nothing). checks.yml's step that runs a shard's test files
is run itself, on a toy tests/ folder.

Seen red on the tree without ci.yml (the first FAIL lines):
  FAIL: .github/workflows/ci.yml exists
  FAIL: ci.yml calls ./.github/workflows/checks.yml: no ci.yml
  FAIL: ci.yml has a job named `All checks`: no ci.yml
Seen red on the first ci.yml (7048280), for the two checks added after review:
  FAIL: ci.yml is sound: got ['the new-commits gitleaks scan does not pass --ignore-gitleaks-allow', '`All checks` lets a skipped job pass'], want []
Seen red on the ci.yml whose scans skipped merge commits, for the parts in SCANS and for the step run on a toy repository:
  FAIL: ci.yml is sound: got ['gitleaks, new commits: does not read merge commits', 'gitleaks, new commits: does not count the range on a line of its own', ...], want []
  FAIL: the scan reads the text typed in a merge: commit <the merge> ... merge master (no diff under it)
  FAIL: a base that is no commit fails the new-commits step before docker: exit 0, docker ['run', '--rm', ...]: ... fatal: Invalid revision range
Seen red on a ci.yml whose scans lost `2>&1 | tee "$RUNNER_TEMP/gitleaks.log"`, for the TEE rows (without them the suite passed):
  FAIL: ci.yml is sound: got ['gitleaks, new commits: does not log what git says in gitleaks', ...], want []
Seen red on the ci.yml whose `pull_request` types listed `ready_for_review`:
  FAIL: ci.yml is sound: got ['ci.yml starts a run when a draft is marked ready, though its head has one, against the default branch as it was then'], want []
Seen red on the step that ran a shard's files one after the other, in the glob's order:
  FAIL: shards: the two files of shard 1 ran side by side, the red file fails shard 2 alone, a 77 fails none: got [1, 0, 0], want [0, 1, 0]
The other added checks are negative controls on mutated text.
"""
import glob
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex import sysutil  # noqa: E402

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


def steps(text):
    """{step name: its block of text} for the named steps of the gitleaks job."""
    parts = re.split(r"^      - name: (.*)$", jobs(text).get("gitleaks", ""), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


NEW = "gitleaks, new commits"
FULL = "gitleaks, full history (when the baseline or a gitleaks config changes)"
GIT_ERROR = """          if grep -qF '[git] ' "$RUNNER_TEMP/gitleaks.log"; then
            echo "git failed inside gitleaks, so not every commit was read"
            exit 1
          fi
"""
TEE = ' \\\n            2>&1 | tee "$RUNNER_TEMP/gitleaks.log"\n'
# (step, the text it must hold, the same text with the part taken out, what is then wrong)
SCANS = (
    (NEW, " --ignore-gitleaks-allow ", " ", "does not pass --ignore-gitleaks-allow"),
    (NEW, '--log-opts="--text ', '--log-opts="', "does not pass --text"),
    (NEW, '--remerge-diff $range"', '$range"', "does not read merge commits"),
    (NEW, '\n          count=$(git rev-list --count "$range")', '\n          echo "$(git rev-list --count "$range")"', "does not count the range on a line of its own"),
    (NEW, ' -v "$PWD/.git:/repo/.git" ', ' -v "$PWD/.git:/repo/.git:ro" ', "mounts .git read-only"),
    (FULL, '--log-opts="--full-history --all --diff-filter=tuxdb ', '--log-opts="', "drops gitleaks' own git options"),
    (FULL, "--text ", "", "does not pass --text"),
    (FULL, '--remerge-diff"', '"', "does not read merge commits"),
    (FULL, ' -v "$PWD:/repo" ', ' -v "$PWD:/repo:ro" ', "mounts .git read-only"),
) + tuple(row for step in (NEW, FULL) for row in (
    (step, TEE, "\n", "does not log what git says in gitleaks"),
    (step, GIT_ERROR, "", "does not look for an error of git"),
    (step, "\n          set -o pipefail\n", "\n", "loses gitleaks' exit code in the pipe"),
))


def judge(text):
    """The problems of a ci.yml text, [] when it is sound."""
    out = []
    code = live(text)
    if re.search(r"^  pull_request:", code, re.M) is None:
        out.append("ci.yml has no uncommented `pull_request:` trigger")
    if re.search(r"^    uses: \./\.github/workflows/checks\.yml(\s|$)", code, re.M) is None:
        out.append("ci.yml does not call ./.github/workflows/checks.yml")
    if re.search(r"^    types: .*\bready_for_review\b", code, re.M):
        out.append("ci.yml starts a run when a draft is marked ready, though its head has one, against the default branch as it was then")
    scans = steps(code)
    out += ["%s: %s" % (step, problem) for step, part, _, problem in SCANS if part not in scans.get(step, "")]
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


def group_of(text, names):
    """The concurrency group of a workflow text for one run: each `${{ a || b }}` is the first of its names with a value in `names`, whose
    keys are GitHub's own (`github.run_id`). A name that `names` lacks is a KeyError."""
    line = re.search(r"^concurrency:\n  group: (.*)$", text, re.M).group(1)
    return re.sub(r"\$\{\{ (.*?) \}\}", lambda m: next((v for v in [names[n.strip()] for n in m.group(1).split("||")] if v), ""), line)


def check_groups(text):
    """What is wrong with the concurrency groups of a ci.yml text: two pushes to the default branch have two, two pushes of one PR have one."""
    def push(run):
        return group_of(text, {"github.workflow": "CI", "github.event.pull_request.number": "", "github.ref": "refs/heads/main", "github.run_id": run})

    def pr(number, run):
        return group_of(text, {"github.workflow": "CI", "github.event.pull_request.number": number, "github.ref": "refs/pull/%s/merge" % number,
                               "github.run_id": run})
    out = []
    if push("101") == push("102"):
        out.append("two pushes to the default branch share the group %s" % push("101"))
    if pr("7", "103") != pr("7", "104"):
        out.append("two pushes of one PR have the groups %s and %s" % (pr("7", "103"), pr("7", "104")))
    if pr("7", "103") == pr("8", "105"):
        out.append("two PRs share the group %s" % pr("7", "103"))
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
    refused("a ci.yml that runs on ready_for_review, though its head has a run", ci.replace("reopened]", "reopened, ready_for_review]"), "marked ready")
    refused("a ci.yml whose pull_request trigger is commented out", ci.replace("\n  pull_request:", "\n  # pull_request:"), "pull_request")
    refused("an `All checks` without `if: always()`", ci.replace("    if: always()\n", ""), "always()")
    refused("`All checks` that lets a skipped job pass", ci.replace("contains(needs.*.result, 'skipped')", "contains(needs.*.result, 'nothing')"), "skipped")
    for step, part, without, problem in SCANS:
        block = steps(ci).get(step, "")
        s.eq("negative control: a scan that %s is refused for that alone (%s)" % (problem, step),
             judge(ci.replace(block, block.replace(part, without))), ["%s: %s" % (step, problem)])
    # a job header with a trailing comment is a job (D): found by jobs(), and left out of `needs` it is refused
    s.eq("a job header with a trailing comment is still a job", sorted(jobs("jobs:\n  extra: # new\n    name: x\n")), ["extra"])
    refused("a job `extra: # new` left out of `needs`", ci.rstrip("\n") + "\n\n  extra: # new\n    runs-on: ubuntu-latest\n", "does not need extra")
    s.eq("ci.yml: a group for each push to the default branch, one for each PR", check_groups(ci), [])
    for names, want in (("github.event.pull_request.number || github.ref", ["two pushes to the default branch share the group CI-refs/heads/main"]),
                        ("github.run_id", ["two pushes of one PR have the groups CI-103 and CI-104"])):
        s.eq("negative control: a group by %s is refused" % names,
             check_groups(re.sub(r"^(  group: .*-\$\{\{ ).*( \}\})$", lambda m: m.group(1) + names + m.group(2), ci, flags=re.M)), want)
    for wrong in ("run_id", "github.run.id"):
        try:
            got = check_groups(ci.replace("|| github.run_id }}", "|| %s }}" % wrong))
        except KeyError as e:
            got = e.args[0]
        s.eq("negative control: a group by %s, no name of GitHub's, is a KeyError" % wrong, got, wrong)
    s.ok("on: has push to master", re.search(r"^  push:\n    branches: \[master\]", ci, re.M) is not None)


def new_commits_step(script, repo, base):
    """(exit code, output, docker's arguments or None when it was not called) of the step's own script, as GitHub runs it (`bash -e FILE`)."""
    tmp = helpers.mkdtemp("apex-scan-")
    log = os.path.join(tmp, "docker.json")
    helpers.stub(os.path.join(tmp, "bin"), "docker", "import json, sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n" % log)
    env = helpers.clean_env(BASE=base, HEAD=helpers.git(repo, "rev-parse", "HEAD").strip(), RUNNER_TEMP=tmp.replace("\\", "/"),
                            PATH=os.path.join(tmp, "bin") + os.pathsep + os.environ["PATH"])
    r = subprocess.run([bash, "-e", helpers.write(tmp, "step.sh", script)], cwd=repo, env=sysutil.shell_env(env), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    args = None
    if os.path.exists(log):
        with open(log, encoding="utf-8") as f:
            args = json.load(f)
    return r.returncode, r.stdout + r.stderr, args


# the new-commits step run on a toy repository: a merge that types new text and brings old text of the base
try:
    bash = sysutil.posix_shell()
except FileNotFoundError:
    bash = ""
if not os.path.basename(bash).startswith("bash"):
    helpers.not_run_case("the new-commits step on a toy repository", "no bash")
elif os.path.isfile(ci_path):
    script = re.sub(r"^ {10}", "", steps(read(ci_path))[NEW].split("        run: |\n")[1].split("\n      #")[0], flags=re.M) + "\n"
    repo = helpers.toy_repo({"a.txt": "one\n"})
    helpers.git(repo, "switch", "-q", "-c", "pr")
    helpers.write(repo, "pr.txt", "pr\n")
    helpers.git(repo, "add", "pr.txt")
    helpers.git(repo, "commit", "-q", "-m", "pr")
    helpers.git(repo, "switch", "-q", "master")
    helpers.write(repo, "old.txt", "old text of the base\n")
    helpers.git(repo, "add", "old.txt")
    helpers.git(repo, "commit", "-q", "-m", "master moves on")
    base = helpers.git(repo, "rev-parse", "HEAD").strip()
    helpers.git(repo, "switch", "-q", "pr")
    helpers.git(repo, "merge", "-q", "--no-commit", "master")
    helpers.write(repo, "a.txt", "one\ntyped in the merge\n")
    helpers.git(repo, "add", "a.txt")
    helpers.git(repo, "commit", "-q", "-m", "merge master")
    s.eq("the toy merge has two parents", len(helpers.git(repo, "rev-parse", "HEAD^@").split()), 2)

    rc, text, args = new_commits_step(script, repo, base)
    opts = [a.split("=", 1)[1] for a in args or [] if a.startswith("--log-opts=")]
    if s.ok("the new-commits step calls docker with one --log-opts and passes", rc == 0 and len(opts) == 1, "exit %s, %r: %s" % (rc, args, text)):
        printed = helpers.git(repo, "log", "-p", "-U0", *shlex.split(opts[0]))
        s.ok("the scan reads the text typed in a merge", "+typed in the merge" in printed, printed)
        s.ok("the scan does not read the base's old text again", "old text of the base" not in printed, printed)
    rc, text, args = new_commits_step(script, repo, "1" * 40)
    s.ok("a base that is no commit fails the new-commits step before docker", rc != 0 and args is None, "exit %s, docker %r: %s" % (rc, args, text))

# the step of checks.yml that runs a shard's test files, run for its three shards on a toy tests/ folder. The files named after the
# slow families are dealt first, so test_close_a and test_m fall to shard 1; each waits for the other to have started.
PAIR = """import os, sys, time
open(%r, "w").close()
until = time.monotonic() + 30
while not os.path.exists(%r):
    if time.monotonic() > until:
        sys.exit("the other file of this shard never ran beside this one")
    time.sleep(0.05)
"""
TOY = {"test_close_a.py": PAIR % ("a", "m"), "test_close_d.py": "", "test_wave_b.py": "raise SystemExit(77)\n", "test_m.py": PAIR % ("m", "a"),
       "test_n.py": "print('planted 1')\nprint('planted 2')\nraise SystemExit(1)\n", "test_o.py": ""}


def shards(script, shell, files):
    """[(exit code, output)] of the step's script for shard 1, 2 and 3, on a toy folder holding `files` under tests/."""
    top = helpers.mkdtemp("apex-shard-")
    for name, text in files.items():
        helpers.write(top, "tests/" + name, text)
    step = helpers.write(top, "step", script)
    cmd = [sys.executable, step] if shell.startswith("python") else [sysutil.posix_shell(), "-e", step]
    out = []
    for n in "123":
        r = subprocess.run(cmd, cwd=top, env=helpers.clean_env(SHARD=n), capture_output=True, text=True, encoding="utf-8", errors="replace")
        out.append((r.returncode, (r.stdout + r.stderr).replace("\r\n", "\n").replace("tests\\", "tests/")))  # Windows' glob
    return out


block = jobs(read(os.path.join(WF, "checks.yml")))["tests"].split("      - name: run this shard's test files\n")[1]
script = re.sub(r"^ {10}", "", block.split("        run: |\n")[1], flags=re.M)
shell = (re.search(r"^        shell: (.*)$", block, re.M) or [None, "bash"])[1]
got = shards(script, shell, TOY)
text = "".join(o for _, o in got)
s.eq("shards: the two files of shard 1 ran side by side, the red file fails shard 2 alone, a 77 fails none", [c for c, _ in got], [0, 1, 0])
s.eq("shards: every file ran once", sorted(re.findall(r"^== tests/(\S+)$", text, re.M)), sorted(TOY))
s.eq("shards: a file is named when it starts, before its block, so that a hung one is in the log",
     [f for f in sorted(TOY) if not -1 < text.find("start tests/%s\n" % f) < text.find("== tests/%s\n" % f)], [])
s.eq("shards: the count lines add up", re.findall(r"^shard (\d)/3: (\d+) test file\(s\) of (\d+)$", text, re.M), [(n, "2", "6") for n in "123"])
s.ok("shards: a file's output is printed whole under its name", "== tests/test_n.py\nplanted 1\nplanted 2\nFAILED: tests/test_n.py exited 1\n" in text, text)
s.ok("shards: a 77 is named", "NOT RUN, NOT ARMED: tests/test_wave_b.py exited 77" in text, text)
got = shards(script, shell, {"test_m.py": "", "test_o.py": ""})
s.eq("shards: a shard that got no file fails", [c for c, _ in got], [0, 0, 1])

# the gitleaks install step of checks.yml, run for the archive of each runner with no `unzip`, as the Git Bash of the Windows runner
# has none. `curl`, `unzip` and `python` are shell functions, so nothing is fetched and the machine's own unzip is never found.
# Seen red on a step that unpacked the zip with unzip:
#   FAIL: the gitleaks step unpacks the .zip with no unzip: exit 127, ...: unzip: command not found
INSTALL = """curl() { cp "$TOY/$FILE" .; }
unzip() { echo "unzip: command not found" >&2; return 127; }
python() { "$PY" "$@"; }
"""
block = jobs(read(os.path.join(WF, "checks.yml")))["typescript"].split("      - name: install gitleaks\n")[1]
script = INSTALL + re.sub(r"^ {10}", "", block.split("        run: |\n")[1].split("\n      - ")[0], flags=re.M) + "\n"
if not os.path.basename(bash).startswith("bash"):
    helpers.not_run_case("the gitleaks install step", "no bash")
else:
    for kind in (".zip", ".tar.gz"):
        top = helpers.mkdtemp("apex-gitleaks-")
        tool = helpers.write(top, "gitleaks", "toy\n")
        name = "toy" + kind
        if kind == ".zip":
            with zipfile.ZipFile(os.path.join(top, name), "w") as z:
                z.write(tool, "gitleaks")
        else:
            with tarfile.open(os.path.join(top, name), "w:gz") as t:
                t.add(tool, "gitleaks")
        with open(os.path.join(top, name), "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        env = helpers.clean_env(FILE=name, SHA256=digest, TOY=top.replace("\\", "/"), PY=sys.executable.replace("\\", "/"),
                                RUNNER_TEMP=top.replace("\\", "/") + "/run", GITHUB_PATH=top.replace("\\", "/") + "/path")
        os.mkdir(os.path.join(top, "run"))
        r = subprocess.run([bash, "-e", helpers.write(top, "step.sh", script)], cwd=top, env=sysutil.shell_env(env), capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        s.ok("the gitleaks step unpacks the %s with no unzip" % kind,
             r.returncode == 0 and os.path.isfile(os.path.join(top, "run", "gitleaks", "gitleaks")),
             "exit %s, %s" % (r.returncode, r.stdout + r.stderr))

# every `uses:` of every workflow
files =sorted(glob.glob(os.path.join(WF, "*.yml")) + glob.glob(os.path.join(WF, "*.yaml")))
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
