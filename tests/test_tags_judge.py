#!/usr/bin/env python3
"""`apex tags judge --ask FILE`: the gate's own answer about paths, a catalogue and patterns, as JSON, for the programs that ask.

The data is the real catalogue of apex (this repository's .github/tags.json) and that of plasma.

copied-from: plasma .github/tags.json @2410a587 (PLASMA below: the floors and globs word for word, the descriptions left out)

Seen red before the verb existed:
  FAIL: plasma: judge answers: exit 2: apex tags: unknown verb: judge (arm|audit|check|label|list|record|sync)
and with only the project's own catalogue read (core.tags._kept empty):
  FAIL: plasma: tests/fixtures/toy-gate/.github/workflows/review-gate.yml: no area:gate, want area:gate: got 'medium' []
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

s = helpers.Suite()


def tag(floor, *paths):
    return {"floor": floor, "paths": list(paths)}


PLASMA = {"schema": 1, "unmatched": "medium", "tags": {
    "area:docs": tag("low", "**/*.md", "**/*.png", "**/*.svg"),
    "area:agent-config": tag("medium", "**/CLAUDE.md", "**/CLAUDE.local.md", "**/AGENTS.md", "**/AGENTS.local.md", "**/.claude/**", "**/SKILL.md"),
    "area:core": tag("high", "plasma/cli.py", "plasma/sync.py", "plasma/skills.py", "plasma/plugins.py", "plasma/marketplace.py", "plasma/owned.py",
                     "plasma/uninstall.py", "plasma/configure.py", "plasma/ignoreblock.py", "plasma/gitblock.py",
                     "scripts/sync/**", "scripts/maintenance/**", "examples/**", "tests/sandbox.py", ".gitignore"),
    "area:keystone": tag("critical", "plasma/lib.py"),
    "area:hooks": tag("critical", "hooks/**", "githooks/**", "plasma/hooks.py"),
    "area:secrets": tag("critical", "plasma/mcp.py", "plasma/launch.py", "plasma/memory.py", "scripts/consent/**"),
    "area:gate": tag("critical", ".github/**", ".coderabbit.yaml", "bin/plasma", "plasma/__init__.py", "plasma/testgroup.py", "scripts/dev/dryrun_cmp.py",
                     "scripts/dev/newcomer.py", "scripts/dev/installer_run.py", "scripts/dev/posix_calls.py", "plasma/guard.py", "plasma/publish.py", ".gitleaks*",
                     "repo-kit/kit.py", "repo-kit/files/**/.github/workflows/**", "repo-kit/files/**/.github/zizmor.yml", "repo-kit/skeleton/**")}}
with open(os.path.join(helpers.ROOT, ".github", "tags.json"), encoding="utf-8") as f:
    APEX = json.load(f)

FIXTURE = "tests/fixtures/toy-gate/.github/workflows/review-gate.yml"  # only apex's default catalogue, kept by the gate, names it
SEVERITIES = ["low", "medium", "high", "critical"]
outside = helpers.mkdtemp_nogit("apex-judge-")  # in no repository: a question that carries its catalogue needs none


def judge(ask, cwd=outside):
    helpers.write(outside, "ask.json", ask if isinstance(ask, str) else json.dumps(ask))
    return helpers.apex(cwd, "tags", "judge", "--ask", os.path.join(outside, "ask.json"))


def answer(label, ask, cwd=outside):
    r = judge(ask, cwd)
    if not s.ok("%s: judge answers" % label, r.returncode == 0, "exit %d: %s" % (r.returncode, r.stderr.strip()[:200])):
        return {"catalogue": None, "paths": {}, "patterns": {}, "owner_merges": None, "severities": None}
    return json.loads(r.stdout)


def of(got, path):
    p = got["paths"].get(path) or {}
    return p.get("severity"), p.get("tags")


WANT = {"plasma": (PLASMA, {".github/workflows/checks.yml": ("critical", ["area:gate", "area:protected"]),
                            "plasma/guard.py": ("critical", ["area:gate"]),
                            "plasma/sync.py": ("high", ["area:core"]),
                            "plasma/other.py": ("medium", []),
                            "README.md": ("low", ["area:docs"]),
                            "githooks/pre-commit": ("critical", ["area:hooks"])}),
        "apex": (APEX, {"lib/apex/core/tags.py": ("critical", ["area:apex-engine", "area:gate"]),
                        "lib/apex/config.py": ("high", ["area:apex-engine"]),
                        "agents/executor.md": ("medium", ["area:docs", "area:prompts"]),
                        "gate/review_gate.py": ("critical", ["area:gate"]),
                        "bin/apex": ("medium", []),
                        ".env": ("critical", ["area:protected", "area:secrets"])})}
for name, (catalogue, want) in WANT.items():
    got = answer(name, {"paths": list(want) + [FIXTURE], "patterns": [], "catalogue": catalogue})
    for path, verdict in want.items():
        s.eq("%s: %s" % (name, path), of(got, path), verdict)
    severity, tags = of(got, FIXTURE)
    s.ok("%s: %s: %s area:gate, want area:gate" % (name, FIXTURE, "has" if "area:gate" in (tags or []) else "no"),
         "area:gate" in (tags or []) and severity == "critical", "got %r %r" % (severity, tags))
    s.eq("%s: the checked catalogue, the owner's threshold and the order of the severities" % name,
         (got["catalogue"], got["owner_merges"], got["severities"]), (catalogue, "critical", SEVERITIES))

got = answer("owner_merges", {"paths": [], "patterns": [], "catalogue": dict(PLASMA, owner_merges="medium")})
s.eq("a catalogue's own owner_merges", got["owner_merges"], "medium")

paths = ["README.md", "plasma/lib.py", "plasma/sync.py", "vault", "vault/a/b.txt"]
got = answer("patterns", {"paths": paths, "patterns": ["plasma/*", "**/*.MD", "vault/**", "gone/**"], "catalogue": PLASMA})
s.eq("each pattern covers its paths: any case, a folder's own name, and none", got["patterns"],
     {"plasma/*": ["plasma/lib.py", "plasma/sync.py"], "**/*.MD": ["README.md"], "vault/**": ["vault", "vault/a/b.txt"], "gone/**": []})

# without a catalogue: the one of the default branch, never the working tree's
repo = helpers.toy_repo({".github/tags.json": json.dumps(PLASMA), ".claude/apex.json": json.dumps({"schema": 1, "project": {"default_branch": "master"}})})
helpers.write(repo, ".github/tags.json", json.dumps(APEX))
got = answer("no catalogue", {"paths": ["plasma/sync.py"], "patterns": []}, repo)
s.eq("no catalogue: the default branch's is read", (got["catalogue"], of(got, "plasma/sync.py")), (PLASMA, ("high", ["area:core"])))

wrong = {"schema": 1, "unmatched": "medium", "tags": {"area:docs": tag("huge", "**/*.md")}}
WHY = "tags.area:docs.floor: is 'huge', not one of low|medium|high|critical"
r = judge({"paths": [], "patterns": [], "catalogue": wrong})
s.eq("a wrong catalogue: exit 2 with the reason", (r.returncode, r.stdout, r.stderr), (2, "", "apex tags: catalogue: %s\n" % WHY))
helpers.write(repo, ".github/tags.json", json.dumps(wrong))
helpers.git(repo, "commit", "-qam", "wrong")
today = helpers.apex(repo, "tags", "list")
s.eq("the other verbs still end with 1 for it", (today.returncode, WHY in today.stderr), (1, True))
r = judge({"paths": [], "patterns": []}, repo)
s.eq("a wrong catalogue on the default branch: exit 2 in the words of today", (r.returncode, r.stderr), (2, today.stderr))

for label, ask in (("not JSON", "{"), ("not an object", "[]"), ("a misspelt key", {"path": [], "patterns": []}),
                   ("paths that are one text", {"paths": "a.py", "patterns": []}), ("a pattern that is a number", {"paths": [], "patterns": [1]})):
    r = judge(ask)
    s.ok("a question that is %s: exit 2 and one line" % label, r.returncode == 2 and r.stderr.startswith("apex tags: ") and len(r.stderr.splitlines()) == 1,
         "exit %d: %s" % (r.returncode, r.stderr.strip()[:300]))
r = helpers.apex(outside, "tags", "judge")
s.eq("judge without --ask: exit 2", (r.returncode, "--ask FILE" in r.stderr), (2, True))

s.done()
