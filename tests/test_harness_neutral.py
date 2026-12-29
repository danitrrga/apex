#!/usr/bin/env python3
"""The apex CLI serves Claude Code, Codex and agy alike: a role's worker runs the agent `.claude/apex.json` names for it (`agents`,
default `claude`, so a file without the key behaves as before), its model is checked against that agent's names, `wave run` passes the
agent to `orca worker-start`, and the session id is read from the harness's own variable (agy: ANTIGRAVITY_CONVERSATION_ID, probed live;
Codex: CODEX_THREAD_ID, from its docs, unproven live; Claude Code: CLAUDE_CODE_SESSION_ID) or the explicit argument.

Orca is faked at its one seam, `orca.call` (every `orca` command apex runs goes through it): the argv is recorded and a JSON envelope
answered, as the real `orca` prints it.

Seen red before the change:
  FAIL: a role configured antigravity loads: raised ConfigError: ...models.executor.small is 'gemini-4-neon-high', not a model alias (sonnet, opus, haiku, fable)...
  FAIL: orca.start passes the agent: raised TypeError: start() got an unexpected keyword argument 'agent'
  FAIL: wave run's launch starts the role's agent: got ['--agent', 'claude', '--model', 'gemini-4-neon-high'], want ['--agent', 'antigravity', ...]
  FAIL: agy's ANTIGRAVITY_CONVERSATION_ID is the session id: got None, want 'agy-1'
  FAIL: the no-session error names every harness, not Claude Code alone: got 'no session id: pass one or run inside Claude Code (CLAUDE_CODE_SESSION_ID)'

Delivery per harness (14.3 T1), seen red before the change:
  FAIL: no text of skills, playbooks, agents or templates names ${CLAUDE_PLUGIN_ROOT}: 30 lines in 14 files name it: agents/demo.md:36, ...
  FAIL: apex path playbooks/orchestrating.md: exit code: got 2, want 0   (`apex path` is an unknown verb)
  FAIL: agents/render.py exists
  FAIL: `/apex:` appears in skills, playbooks, agents and templates only on a line that says `Claude Code`: 28 lines, first ['playbooks/orchestrating.md:1', ...]
  FAIL: the manifest's harness lists claude, codex and agy: got ['agy', 'claude'], want ['agy', 'claude', 'codex']
  FAIL: bin/apex --help with a planted bin/re.py: it was not imported: got ['bin-re'], want []   (and bin/importlib.py, bin/json.py)
  FAIL: bin/apex phase list with a planted lib/argparse.py: it was not imported: got ['lib-argparse'], want []   (and lib/json.py)
  FAIL: the shim runs bin/apex with -P under a python3 that accepts it: [['.../bin/apex', '--help']]
Not red on the head, kept as a guard: a shadowing `apex` on PYTHONPATH (the head's insert(0, LIB) wins over it; an append would not).
Orchestrating from any harness (14.3 T2), seen red before the change (the worker checks sit under `if agent_cmd:` and ran only after it):
  FAIL: agent is a known object: apex.commands.agent loads: No module named 'apex.commands.agent'
  FAIL: agent is a row of routes
  FAIL: head's launch line in Claude Code names the Agent tool and the agent type: got ''   (and Codex, agy, agy inside Claude Code, no variable: got '')
Controls in this file: every planted module runs when its folder is on sys.path; the variable scan and the `/apex:` scan flag a fixture;
the renderer refuses an unknown harness and a source with no description; `apex path` refuses a missing file, an escape, an absolute path.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex import config, state  # noqa: E402
from apex.execute import orca, run as run_mod, spawn  # noqa: E402

s = helpers.Suite()
for k in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID"):
    os.environ.pop(k, None)


def with_file(cfg):
    repo = helpers.toy_repo()
    helpers.write(repo, config.FILE, json.dumps(cfg))
    return repo


def loads(label, cfg):
    try:
        return config.load(with_file(cfg))
    except config.ConfigError as e:
        s.ok("%s: raised ConfigError: %s" % (label, e), False)
        return None


def refused(label, cfg, needle):
    try:
        config.load(with_file(cfg))
        s.ok("%s: refused" % label, False, "it loaded")
    except config.ConfigError as e:
        s.ok("%s: refused naming %r" % (label, needle), needle in str(e), str(e))


agent_of = getattr(config, "agent", lambda c, r: None)  # absent before the change: the checks fail instead of the file


def sizes(name):
    return {z: name for z in config.SIZES}


# ---- the agent of a role and its model -------------------------------------------------------------------------------
cfg = loads("a role configured antigravity loads", {"schema": 1, "agents": {"executor": "antigravity"}, "models": {"executor": sizes("gemini-4-neon-high")}})
if cfg:
    s.eq("config.agent: the configured role", agent_of(cfg, "executor"), "antigravity")
    s.eq("config.agent: a role with no entry is claude", agent_of(cfg, "reviewer"), "claude")
cfg = loads("a file without `agents` loads as before", {"schema": 1, "models": {"executor": sizes("opus")}})
if cfg:
    s.eq("config.agent with no `agents` key: claude", agent_of(cfg, "executor"), "claude")
loads("a role configured codex with a Codex model loads", {"schema": 1, "agents": {"reviewer": "codex"}, "models": {"reviewer": sizes("gpt-5.5-codex")}})
refused("an antigravity role with a Claude alias", {"schema": 1, "agents": {"executor": "antigravity"}, "models": {"executor": sizes("sonnet")}}, "'sonnet'")
refused("a claude role with an agy model", {"schema": 1, "models": {"executor": sizes("gemini-4-neon-high")}}, "'gemini-4-neon-high'")
refused("a codex role with an agy model", {"schema": 1, "agents": {"executor": "codex"}, "models": {"executor": sizes("gemini-4-neon-high")}}, "codex")
refused("an unknown agent", {"schema": 1, "agents": {"executor": "kimi"}}, "'kimi'")
for label, bad_agent in (("list", ["claude"]), ("dict", {"a": 1}), ("int", 123)):
    refused("a non-string agent (%s)" % label, {"schema": 1, "agents": {"executor": bad_agent}}, "agents.executor")
for bad_codex in ("gpt-", "codex-", "gpt-.", "codex-."):
    refused("a malformed Codex model %r" % bad_codex, {"schema": 1, "agents": {"reviewer": "codex"}, "models": {"reviewer": sizes(bad_codex)}}, bad_codex)
refused("an agent for an unknown role", {"schema": 1, "agents": {"boss": "claude"}}, "'boss'")
refused("an antigravity role whose default model stays a Claude alias", {"schema": 1, "agents": {"planner": "antigravity"}}, "planner")

# ---- orca worker-start carries the agent -----------------------------------------------------------------------------
calls = []


def fake_call(*args, timeout=120):
    calls.append(list(args))
    return subprocess.CompletedProcess(["orca"] + list(args), 0, json.dumps({"ok": True, "result": {"dispatchId": "d-1"}}), "")


real_call = orca.call
orca.call = fake_call
try:
    try:
        orca.start("run-1", "spec.md", "gemini-4-neon-high", "/wt", "term-1", agent="antigravity")
        start = [c for c in calls if c[:2] == ["orchestration", "worker-start"]][-1]
        s.eq("orca.start passes the agent and the model", start[start.index("--agent"):start.index("--agent") + 4],
             ["--agent", "antigravity", "--model", "gemini-4-neon-high"])
    except TypeError as e:
        s.ok("orca.start passes the agent: raised TypeError: %s" % e, False)

    # wave run's launch: the role's agent from the run's arguments reaches worker-start; a state without `agents` (a run resumed from
    # before) starts claude
    for label, args, want in (("wave run's launch starts the role's agent", {"agents": {"executor": "antigravity"}}, "antigravity"),
                              ("a run whose arguments carry no agents starts claude", {}, "claude")):
        del calls[:]
        r = run_mod.Run.__new__(run_mod.Run)
        r.args, r.counts, r.st = args, {}, {"workers": {}, "worktrees": [], "terminal": "term-1"}
        r.top = r.main = r.repo = helpers.mkdtemp("apex-launch-")
        r.run, r.part, r.orca_run = "run-1", "/p/10.6-x", "orca-run-1"
        r._check_sender = r.save = lambda *a: None
        r.note = lambda *a: None
        r.spec = lambda job, k: "spec.md"
        real_spawn, real_prep, real_list = spawn.create, orca.prepare_worker, orca.worktree_list
        spawn.create = lambda st, save, **k: {"path": k["main"]}  # the worktree's maker is spawn's, tested in test_spawn.py
        orca.prepare_worker, orca.worktree_list = (lambda *a, **k: None), (lambda *a, **k: [])
        try:
            r.launch(run_mod.Job("T1", "executor", "gemini-4-neon-high", "brief", "abc", None, branch=True))
        finally:
            spawn.create, orca.prepare_worker, orca.worktree_list = real_spawn, real_prep, real_list
        start = [c for c in calls if c[:2] == ["orchestration", "worker-start"]][-1]
        s.eq(label, start[start.index("--agent"):start.index("--agent") + 4], ["--agent", want, "--model", "gemini-4-neon-high"])
finally:
    orca.call = real_call

# ---- prepare puts each launched role's agent in the run's arguments --------------------------------------------------
src = open(os.path.join(helpers.ROOT, "lib", "apex", "execute", "prepare.py"), encoding="utf-8").read()
s.ok("prepare writes `agents` beside `models` in the run's arguments", '"agents": {' in src and "config.agent(cfg" in src)

# ---- the session id --------------------------------------------------------------------------------------------------
for var, val in (("ANTIGRAVITY_CONVERSATION_ID", "agy-1"), ("CODEX_THREAD_ID", "codex-1"), ("CLAUDE_CODE_SESSION_ID", "cc-1")):
    os.environ[var] = val
    try:
        s.eq("%s is the session id" % var, state.session_id(), val)
    finally:
        os.environ.pop(var)
os.environ["CLAUDE_CODE_SESSION_ID"], os.environ["ANTIGRAVITY_CONVERSATION_ID"] = "cc-outer", "agy-inner"
try:
    # agy started from a Claude Code terminal inherits CLAUDE_CODE_SESSION_ID (seen live): the innermost harness's variable wins
    s.eq("in agy started from Claude Code, agy's own id", state.session_id(), "agy-inner")
    s.eq("an explicit id wins over every variable", state.session_id("given-1"), "given-1")
finally:
    os.environ.pop("CLAUDE_CODE_SESSION_ID")
    os.environ.pop("ANTIGRAVITY_CONVERSATION_ID")
try:
    state.write_session(helpers.toy_repo())
    s.ok("no session id: write_session refuses", False)
except state.StateError as e:
    msg = str(e)
    s.ok("the no-session error names every harness, not Claude Code alone", all(w in msg for w in ("Claude Code", "Codex", "agy")), "got %r" % msg)

# ---- delivery per harness (14.3 T1): no Claude-only variable, `apex path`, one neutral agent source, the `/apex:` text, the manifest ------
import importlib.util  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import tomllib  # noqa: E402

PLUGIN_DIRS = ("skills", "playbooks", "agents", "templates")


def plugin_texts(root=helpers.ROOT):
    """{relative path: text} of every file under the dirs a harness loads as instructions."""
    out = {}
    for d in PLUGIN_DIRS:
        for base, _dirs, files in os.walk(os.path.join(root, d)):
            for f in files:
                p = os.path.join(base, f)
                try:
                    out[os.path.relpath(p, root).replace(os.sep, "/")] = open(p, encoding="utf-8").read()
                except UnicodeDecodeError:
                    pass  # a binary asset names no variable
    return out


def lines_with(texts, needle):
    return ["%s:%d" % (rel, n) for rel, t in sorted(texts.items()) for n, ln in enumerate(t.splitlines(), 1) if needle(ln)]


texts = plugin_texts()
s.ok("the plugin text read is not empty (%d files)" % len(texts), len(texts) > 40)
named = lines_with(texts, lambda ln: "CLAUDE_PLUGIN_ROOT" in ln)
files_named = {x.split(":")[0] for x in named}
s.ok("no text of skills, playbooks, agents or templates names ${CLAUDE_PLUGIN_ROOT}", not named,
     "%d lines in %d files name it: %s" % (len(named), len(files_named), ", ".join(named[:3])))
s.ok("control: the same scan finds the variable in a fixture text", lines_with({"a.md": "x ${CLAUDE_PLUGIN_ROOT}/y\n"}, lambda ln: "CLAUDE_PLUGIN_ROOT" in ln) == ["a.md:1"])

# `apex path FILE` prints where a plugin file is, with no harness variable set (cwd is another folder, as in a project's session)
run = helpers.inproc_runner()
elsewhere = helpers.mkdtemp("apex-path-")
r = run(elsewhere, "path", "playbooks/orchestrating.md")
s.eq("apex path playbooks/orchestrating.md: exit code (stderr %r)" % r.stderr[-200:], r.returncode, 0)
printed = r.stdout.strip()
s.ok("apex path prints the absolute path of a file that exists", os.path.isabs(printed) and os.path.isfile(printed), "printed %r" % printed)
s.ok("apex path prints the plugin's own file", printed and os.path.samefile(printed, os.path.join(helpers.ROOT, "playbooks", "orchestrating.md")))
for label, args, code in (("a file the plugin lacks", ["playbooks/nosuch.md"], 1), ("a path out of the plugin", ["../lib/apex/__init__.py"], 2),
                          ("an absolute path", [os.path.join(helpers.ROOT, "NOTICE")], 2), ("no argument", [], 2), ("two arguments", ["NOTICE", "README.md"], 2)):
    r = run(elsewhere, "path", *args)
    s.eq("apex path with %s: exit code (stdout %r)" % (label, r.stdout[:80]), r.returncode, code)
    s.ok("apex path with %s prints no path" % label, not r.stdout.strip())
# every path a text tells the agent to resolve with `apex path` exists in the plugin
asked = set()
for rel, t in texts.items():
    asked.update(re.findall(r"apex path ([A-Za-z0-9_./-]+)", t))
asked = {a for a in asked if "/" in a or "." in a}
s.ok("the texts ask `apex path` for files (%d distinct)" % len(asked), len(asked) >= 10, "found %d" % len(asked))
for a in sorted(asked):
    r = run(elsewhere, "path", a)
    s.ok("`apex path %s` of a text resolves" % a, r.returncode == 0 and os.path.isfile(r.stdout.strip()), "rc %d, stderr %r" % (r.returncode, r.stderr[-120:]))

# the 12 agents: one neutral source each, rendered for Claude Code, agy and Codex
render_py = os.path.join(helpers.ROOT, "agents", "render.py")
s.ok("agents/render.py exists", os.path.isfile(render_py))
if os.path.isfile(render_py):
    spec = importlib.util.spec_from_file_location("apex_agents_render", render_py)
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    roles = sorted(f[:-3] for f in os.listdir(os.path.join(helpers.ROOT, "agents")) if f.endswith(".md"))
    s.eq("the agents folder holds 12 roles, one source file each", len(roles), 12)
    AGY_TOOLS = {"Read": "read_file", "Write": "write_file", "Edit": "edit_file", "Bash": "run_command", "WebSearch": "search_web"}
    for role in roles:
        src = open(os.path.join(helpers.ROOT, "agents", role + ".md"), encoding="utf-8").read()
        head, body = re.match(r"---\n(.*?)\n---\n(.*)\Z", src, re.S).groups()
        meta = dict(ln.split(": ", 1) for ln in head.splitlines())
        s.eq("%s: Claude's form keeps `tools:` and `color:` of the source" % role, render.render(src, "claude"), src)
        agy = render.render(src, "agy")
        want_tools = [AGY_TOOLS[t] for t in meta["tools"].split(", ") if t in AGY_TOOLS]
        got_tools = re.findall(r"^  - (\S+)$", agy.split("\n---\n")[0], re.M)
        s.eq("%s: agy's tools are the mapped names of the neutral ones" % role, got_tools, want_tools)
        s.ok("%s: agy's form has no `color:`, keeps the name and the body" % role, "color:" not in agy.split("\n---\n")[0] and "name: %s\n" % role in agy and body.strip() in agy)
        cx = tomllib.loads(render.render(src, "codex"))
        s.eq("%s: Codex's TOML has name, description and the body as developer_instructions" % role,
             cx, {"name": role, "description": meta["description"], "developer_instructions": body.strip() + "\n"})
    for label, call in (("an unknown harness", lambda: render.render("---\nname: a\ndescription: d\ntools: Read\ncolor: red\n---\nbody\n", "kimi")),
                        ("a source with no description", lambda: render.render("---\nname: a\ntools: Read\n---\nbody\n", "codex"))):
        try:
            call()
            s.ok("control: %s is refused" % label, False, "it rendered")
        except ValueError as e:
            s.ok("control: %s is refused with a ValueError" % label, bool(str(e)))

# `/apex:<skill>` is a Claude Code command: text elsewhere names the skill; a line that writes the slash form says where it works
slash = lines_with(texts, lambda ln: "/apex:" in ln and "Claude Code" not in ln)
s.ok("`/apex:` appears in skills, playbooks, agents and templates only on a line that says `Claude Code`", not slash, "%d lines, first %s" % (len(slash), slash[:3]))
s.ok("control: the same scan flags a bare slash command and passes a qualified one",
     lines_with({"a.md": "type /apex:execute\nin Claude Code type /apex:execute\n"}, lambda ln: "/apex:" in ln and "Claude Code" not in ln) == ["a.md:1"])

# the manifest: one harness list, read by plasma's adapters
manifest = json.load(open(os.path.join(helpers.ROOT, "plasma-plugin.json"), encoding="utf-8"))
s.eq("the manifest's harness lists claude, codex and agy", sorted(manifest.get("harness", [])), ["agy", "claude", "codex"])

# ---- bin/apex: neither bin/ nor lib/ is on sys.path, and the apex package is the one beside it (DTC-378) --------------------------
shadow = helpers.mkdtemp("apex-shadow-")
plugin = os.path.join(shadow, "plugin")
os.makedirs(os.path.join(plugin, "bin"))
shutil.copy(os.path.join(helpers.ROOT, "bin", "apex"), os.path.join(plugin, "bin", "apex"))
shutil.copytree(os.path.join(helpers.ROOT, "lib"), os.path.join(plugin, "lib"), ignore=shutil.ignore_patterns("__pycache__"))
marks = os.path.join(shadow, "marks")
os.makedirs(marks)
planted = (("bin", "re"), ("bin", "importlib"), ("bin", "json"), ("lib", "argparse"), ("lib", "json"), ("site", "apex"))
site = os.path.join(shadow, "site-packages")  # PYTHONPATH: where a `pip install`ed apex would sit
toy = helpers.toy_repo()


def plant(where, mod):
    """One planted module at a time: each raises on import, so two together would hide the second behind the first."""
    code = "import os\nopen(os.path.join(os.environ['APEX_MARKS'], %r), 'w').close()\nraise ImportError('planted %s')\n" % ("%s-%s" % (where, mod), mod)
    if where == "site":
        return helpers.write(site, "apex/__init__.py", code)
    return helpers.write(plugin, "%s/%s.py" % (where, mod), code)


for where, mod in planted:
    path = plant(where, mod)
    # control: the plant fires when its folder is on sys.path (an empty `fired` below means not imported, not an inert plant)
    folder = {"bin": os.path.join(plugin, "bin"), "lib": os.path.join(plugin, "lib"), "site": site}[where]
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import %s" % mod, folder], capture_output=True, env=helpers.clean_env(APEX_MARKS=marks))
    s.eq("control: a planted %s/%s.py runs when its folder is on sys.path" % (where, mod), sorted(os.listdir(marks)), ["%s-%s" % (where, mod)])
    os.remove(os.path.join(marks, "%s-%s" % (where, mod)))
    for label, args, py_flags in (("--help", ["--help"], []), ("model executor small", ["model", "executor", "small"], []), ("phase list", ["phase", "list"], []), ("--help under python -P", ["--help"], ["-P"])):
        r = subprocess.run([sys.executable] + py_flags + [os.path.join(plugin, "bin", "apex")] + args, cwd=toy, capture_output=True, text=True,
                           env=helpers.clean_env(APEX_MARKS=marks, PYTHONPATH=site))
        fired = sorted(os.listdir(marks))
        s.eq("bin/apex %s with a planted %s/%s.py: it was not imported" % (label, where, mod), fired, [])
        s.eq("bin/apex %s with a planted %s/%s.py still runs: exit code (stderr %r)" % (label, where, mod, r.stderr[-160:]), r.returncode, 0)
        for f in fired:
            os.remove(os.path.join(marks, f))
    os.remove(path)
# the POSIX shim passes -P to a Python that knows it, and runs without it on one that does not
sh = shutil.which("sh")
entry = os.path.join(helpers.ROOT, "bin", "apex")
if not sh:
    helpers.not_run_case("the shim's -P", "no sh on PATH")
else:
    def shim_run(reject_p):
        d = helpers.mkdtemp("apex-shim-")
        path = helpers.git_tools(d)
        log = os.path.join(d, "calls.txt")
        helpers.stub(d, "python3", "import subprocess, sys\nopen(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
                     "if %r and '-P' in sys.argv[1:]:\n    sys.exit(2)\nsys.exit(subprocess.call([%r] + sys.argv[1:]))\n" % (log, reject_p, sys.executable))
        r = subprocess.run([sh, entry, "--help"], capture_output=True, text=True, env=helpers.clean_env(PATH=path))
        calls = open(log).read().splitlines() if os.path.exists(log) else []
        return r, [c.split() for c in calls if "--help" in c]
    r, runs = shim_run(False)
    s.ok("the shim runs bin/apex with -P under a python3 that accepts it: %s (rc %d, stderr %r)" % (runs, r.returncode, r.stderr[-120:]),
         r.returncode == 0 and runs and runs[-1][0] == "-P" and runs[-1][1:] == [entry, "--help"])
    r, runs = shim_run(True)
    s.ok("the shim runs bin/apex without -P under a python3 that rejects it: %s (rc %d, stderr %r)" % (runs, r.returncode, r.stderr[-120:]),
         r.returncode == 0 and runs and runs[-1] == [entry, "--help"])

# ---- apex agent start|wait: an orchestrator on any harness launches a role's agent as an Orca worker (14.3 T2) -------------------------------
import contextlib  # noqa: E402
import io  # noqa: E402

try:
    agent_cmd = importlib.import_module("apex.commands.agent")
except ImportError as e:
    agent_cmd = None
    s.ok("agent is a known object: apex.commands.agent loads", False, "%s" % e)
s.ok("agent is a row of routes", any(r[0] in ("agent start", "agent wait") for r in __import__("apex.routes", fromlist=["ROWS"]).ROWS))


class FakeOrca:
    """`orca.call` as the real `orca ... --json` answers it: the argv is recorded, the spec file read before the command returns (the
    caller deletes it), and worker-show answers `running` until `settle` calls have been made. `sender` is the terminal the worker was
    started from (`dispatch-show` names it `creator_handle`, by task: Orca 1.4.310), `title` what `terminal show` says of a terminal.
    `mail` is what a peek lists; `refuse` maps "check" or "worker-read" to Orca's error."""

    def __init__(self, final="succeeded", reply="done /w/.apex-agent/r/T1/report.json commits=1", settle=2, sender="term-made",
                 title="apex agent executor", mail=(), refuse=(), liveness="live"):
        self.calls, self.specs, self.shows, self.final, self.reply, self.settle = [], [], 0, final, reply, settle
        self.sender, self.title = sender, title
        self.mail, self.refuse, self.liveness = list(mail), dict(refuse), liveness

    def __call__(self, *args, timeout=120):
        args = list(args)
        self.calls.append(args)
        a = args[:2]
        result = {}
        if args[1] in self.refuse:
            return subprocess.CompletedProcess(["orca"] + args, 1, json.dumps({"ok": False, "error": {"code": self.refuse[args[1]], "message": "no"}}), "")
        if a == ["orchestration", "check"]:
            result = {"messages": self.mail}
        elif a == ["terminal", "show"]:
            result = {"terminal": {"connected": True, "title": self.title}}
        elif a == ["terminal", "create"]:
            result = {"terminal": {"handle": "term-made"}}
        elif a == ["orchestration", "run-create"]:
            result = {"runId": "run_1"}
        elif a == ["orchestration", "worker-start"]:
            with open(args[args.index("--spec-file") + 1], encoding="utf-8") as f:
                self.specs.append(f.read())
            result = {"dispatchId": "d-1"}
        elif a == ["orchestration", "worker-show"]:
            self.shows += 1
            result = {"taskId": "task_1", "runId": "run_1", "state": "running" if self.shows < self.settle else self.final, "liveness": self.liveness}
        elif a == ["orchestration", "dispatch-show"]:
            result = {"dispatch": {"id": "d-1", "task_id": args[args.index("--task") + 1], "creator_handle": self.sender}}
        elif a == ["orchestration", "worker-read"]:
            result = {"transcript": {"messages": [{"role": "assistant", "blocks": [{"type": "text", "text": self.reply}]}], "limited": False}}
        return subprocess.CompletedProcess(["orca"] + args, 0, json.dumps({"ok": True, "result": result}), "")

    def of(self, *head):
        return [c for c in self.calls if c[:len(head)] == list(head)]


def agent_run(fake, cfg, *argv, term="term-own", err=None):
    """(exit code, stdout) of `apex agent <argv>` in a toy repo holding `cfg`, with Orca faked and `term` as the terminal handle ('' for none)."""
    repo = with_file(cfg)
    helpers.write(repo, "brief.md", "# Brief: do the thing\n")
    out, saved, cwd = io.StringIO(), dict(os.environ), os.getcwd()
    os.environ["APEX_AGENT_POLL_S"] = "0"
    os.environ.pop("ORCA_TERMINAL_HANDLE", None)
    if term:
        os.environ["ORCA_TERMINAL_HANDLE"] = term
    real = orca.call
    orca.call = fake
    os.chdir(repo)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err or io.StringIO()):
            code = agent_cmd.main([w.replace("<brief>", os.path.join(repo, "brief.md")) for w in argv])
    finally:
        os.chdir(cwd)
        orca.call = real
        os.environ.clear()
        os.environ.update(saved)
    return code, out.getvalue()


if agent_cmd:
    exec_body = orca.agent_body("executor")
    fake = FakeOrca()
    said = io.StringIO()
    code, out = agent_run(fake, {"schema": 1, "models": {"executor": sizes("opus")}}, "start", "executor", "--size", "big", "--brief", "<brief>", err=said)
    # a worker's question is heard by `apex agent wait` alone, so the start says to run it, outside the JSON. Seen red: FAIL: agent start says that only ...: ''
    s.ok("agent start says that only `apex agent wait` hears a question of the worker: %r" % said.getvalue(), "`apex agent wait d-1`" in said.getvalue() and "question" in said.getvalue())
    s.eq("agent start executor: exit code", code, 0)
    start = (fake.of("orchestration", "worker-start") or [[]])[0]
    s.eq("agent start executor: the configured agent and model reach worker-start", start[start.index("--agent"):start.index("--agent") + 4] if "--agent" in start else start,
         ["--agent", "claude", "--model", "opus"])
    s.ok("agent start: the worker is started in the caller's worktree", any(w.startswith("path:") for w in start), "%s" % start)
    s.ok("agent start: the spec holds the body of agents/executor.md", fake.specs and exec_body in fake.specs[0])
    s.ok("agent start: the spec names the brief", fake.specs and "brief.md" in fake.specs[0])
    s.ok("agent start: the spec carries no front matter of the agent file", fake.specs and "color:" not in fake.specs[0])
    try:
        info = json.loads(out)
    except ValueError:
        info = {}
    s.eq("agent start prints the dispatch and the run", [info.get("dispatch"), info.get("run")], ["d-1", "run_1"])
    s.ok("agent start from the caller's own terminal makes none", not fake.of("terminal", "create"))
    s.ok("the spec file is gone once the worker started", fake.calls and not os.path.exists(start[start.index("--spec-file") + 1]))

    fake = FakeOrca()
    agent_run(fake, {"schema": 1, "agents": {"reviewer": "antigravity"}, "models": {"reviewer": sizes("gemini-4-neon-high")}}, "start", "reviewer", "--brief", "<brief>")
    start = (fake.of("orchestration", "worker-start") or [[]])[0]
    s.eq("agent start reviewer: the role's agent is antigravity, its model the configured one",
         start[start.index("--agent"):start.index("--agent") + 4] if "--agent" in start else start, ["--agent", "antigravity", "--model", "gemini-4-neon-high"])

    fake = FakeOrca()
    code, out = agent_run(fake, {"schema": 1}, "start", "executor", "--brief", "<brief>", term="")
    s.eq("agent start with no terminal of its own: a terminal is made and named as the sender",
         [len(fake.of("terminal", "create"))] + [c[c.index("--from") + 1] for c in fake.of("orchestration", "worker-start")], [1, "term-made"])

    fake = FakeOrca()
    code, out = agent_run(fake, {"schema": 1}, "wait", "d-1")
    s.eq("agent wait: returns 0 once the worker succeeded", code, 0)
    s.eq("agent wait: asked until the worker settled", len(fake.of("orchestration", "worker-show")), 2)
    s.ok("agent wait prints the worker's reply line", "report.json commits=1" in out, out)
    # Red before: FAIL: agent wait: two turns ask who made the task once, and its close once: got [2, 3], want [2, 2]
    fake = FakeOrca(settle=3)
    agent_run(fake, {"schema": 1}, "wait", "d-1")
    s.eq("agent wait: two turns ask who made the task once, and its close once", [len(fake.of("orchestration", x)) for x in ("check", "dispatch-show")], [2, 2])
    fake = FakeOrca(final="failed")
    code, out = agent_run(fake, {"schema": 1}, "wait", "d-1")
    s.eq("agent wait: a worker that failed exits 1", code, 1)
    # The tab `start` made is closed by `wait`, untold, once the worker settled. Red before: FAIL: agent wait closes the tab start made (settled `succeeded`):
    # got [], want [['terminal', 'close', '--terminal', 'term-made', '--json']]
    CLOSED = [["terminal", "close", "--terminal", "term-made", "--json"]]
    for final in ("succeeded", "failed", "stopped"):
        fake = FakeOrca(final=final)
        agent_run(fake, {"schema": 1}, "wait", "d-1")
        s.eq("agent wait closes the tab start made (settled `%s`)" % final, fake.of("terminal", "close"), CLOSED)
    # controls: a terminal that is not that tab, the caller's own, a worker still running
    for label, kw, term, argv in (("a terminal of another title", {"title": "my shell"}, "term-own", []), ("no title", {"title": None}, "term-own", []),
                                  ("no sender named", {"sender": None}, "term-own", []), ("the caller's own terminal", {}, "term-made", []),
                                  ("the timeout passed", {"settle": 99}, "term-own", ["--timeout", "0"])):
        fake = FakeOrca(**kw)
        agent_run(fake, {"schema": 1}, "wait", "d-1", *argv, term=term)
        s.eq("control: agent wait leaves %s open" % label, fake.of("terminal", "close"), [])
    # A worker's question ends the wait. Red before: FAIL: agent wait: a question exits 3: got 124, want 3
    def mail(n, type="question", **payload):
        return {"id": "msg_%d" % n, "type": type, "subject": "Subject %d" % n, "body": "Body %d" % n, "payload": dict({"taskId": "task_1", "dispatchId": "d-1"}, **payload)}

    def told(out):
        return [json.loads(line) for line in out.splitlines()]

    # one object, the oldest question of this dispatch. Red before: FAIL: agent wait: another worker's question and Orca's own escalation do not end it: got (3, ...), want (124, '')
    foreign = [mail(1, dispatchId="d-2"), mail(2, "escalation", failureKind="usageLimitReached")]  # another worker's, and a notice of Orca's own, which nothing would clear
    code, out = agent_run(FakeOrca(settle=99, mail=foreign + [mail(3, "escalation"), mail(4)]), {"schema": 1}, "wait", "d-1", "--timeout", "0")
    s.eq("agent wait: exits 3 with the oldest question of this dispatch", (code, told(out)),
         (3, [{"state": "escalation", "question": "Subject 3\n\nBody 3", "answer": "apex agent answer d-1 --body-file -"}]))
    code, out = agent_run(FakeOrca(settle=99, mail=foreign), {"schema": 1}, "wait", "d-1", "--timeout", "0")
    s.eq("agent wait: another worker's question and Orca's own escalation do not end it", (code, out), (124, ""))
    code, out = agent_run(FakeOrca(settle=1, mail=[mail(1)]), {"schema": 1}, "wait", "d-1")
    s.eq("control: agent wait: settled wins over a question", (code, told(out)[0]["state"]), (0, "succeeded"))
    # a worker that ended is not reopened by a late answer. Red with the settled condition out of `answer`: got (0, [['orchestration', 'reply', ...]]), want (1, [])
    fake = FakeOrca(settle=1, mail=[mail(1)])
    code, _ = agent_run(fake, {"schema": 1}, "answer", "d-1", "--body-file", "<brief>")
    s.eq("agent answer: a settled worker's unread question gets no reply", (code, fake.of("orchestration", "reply")), (1, []))
    fake = FakeOrca(refuse={"check": "consumer_fenced"})
    code, out = agent_run(fake, {"schema": 1}, "wait", "d-1")
    s.eq("agent wait: a refused peek does not end the wait", (code, told(out)[0]["state"], len(fake.of("orchestration", "check"))), (0, "succeeded", 1))
    # A session that exited without settling ends the wait with exit 1 and its last line (Orca keeps it `ready`, liveness `exited`). Red before:
    # FAIL: agent wait: an exited worker that is not settled ends the wait with its last line: got (124, []), want (1, [{'state': 'ready', ...}])
    code, out = agent_run(FakeOrca(final="ready", settle=1, liveness="exited"), {"schema": 1}, "wait", "d-1", "--timeout", "0")
    s.eq("agent wait: an exited worker that is not settled ends the wait with its last line", (code, told(out)),
         (1, [{"state": "ready", "line": "done /w/.apex-agent/r/T1/report.json commits=1"}]))
    code, out = agent_run(FakeOrca(final="ready", settle=1), {"schema": 1}, "wait", "d-1", "--timeout", "0")
    s.eq("control: agent wait: a ready worker that is live is waited on", (code, out), (124, ""))
    # Orca down past the bound ends each verb with exit 1, whichever call met it
    for label, call, argv in (("wait, worker-show", "worker-show", ["wait", "d-1"]), ("wait, the peek", "check", ["wait", "d-1"]),
                              ("answer", "worker-show", ["answer", "d-1", "--body-file", "<brief>"])):
        os.environ["APEX_ORCA_RETRY_S"] = "0"
        try:
            code, _ = agent_run(FakeOrca(settle=99, refuse={call: "runtime_unavailable"}), {"schema": 1}, *argv)
        except Exception as e:
            code = repr(e)
        finally:
            del os.environ["APEX_ORCA_RETRY_S"]
        s.eq("agent %s: Orca down is exit 1" % label, code, 1)
    # with no cursor there is nothing to start again from: the error stands
    fake = FakeOrca(refuse={"worker-read": "source_changed"})
    code, out = agent_run(fake, {"schema": 1}, "wait", "d-1")
    s.eq("control: agent wait: source_changed without a cursor is an error", (code, len(fake.of("orchestration", "worker-read"))), (1, 1))

    # The whole path on the toy Orca of the wave runs: ask, be told, answer with the printed command, settle
    import shlex  # noqa: E402
    import wave_run_world as toy  # noqa: E402

    def toy_worker(unit, **behave):
        """(world, its environment, dispatch) of a worker `apex agent start` started in a toy world as `unit`."""
        w = toy.world(behave=behave)
        git_dir = helpers.git(w.cwd, "rev-parse", "--absolute-git-dir").strip()
        helpers.write(git_dir, "apex-worker.json", json.dumps({"role": "executor", "run": "01-alpha-abc-1", "unit": unit}))
        env = w.env(APEX_AGENT_POLL_S="0.05")
        r = helpers.apex(w.cwd, "agent", "start", "executor", "--brief", os.path.join(w.part, "plan.md"), env=env)
        s.eq("toy: agent start %s: exit code (%s)" % (unit, r.stderr[-200:]), r.returncode, 0)
        return w, env, json.loads(r.stdout)["dispatch"]

    def toy_wait(w, env, dispatch, *argv):
        r = helpers.apex(w.cwd, "agent", "wait", dispatch, *argv, env=env)
        return r.returncode, json.loads(r.stdout) if r.stdout.strip() else {}

    w, env, dispatch = toy_worker("A1", units={"A1": {"mode": "ask", "question": "red or blue?\nI need one.", "payload": {"options": ["red", "blue"]}}})
    code, got = toy_wait(w, env, dispatch, "--timeout", "0")
    s.eq("toy: a question ends the wait with exit 3 and its whole text", (code, got.get("question")), (3, "Question\n\nred or blue?\nI need one.\n\nOptions: red, blue"))
    s.eq("toy: an unanswered question returns again", toy_wait(w, env, dispatch, "--timeout", "0"), (3, got))

    def answer(text, *argv):
        r = helpers.apex(w.cwd, *(argv or shlex.split(got["answer"])[1:]), input=text, env=env)
        return r.returncode, len(r.stderr.splitlines()), w.dispatches()[dispatch].get("answered")

    # Red before: FAIL: toy: the printed command takes the answer to the worker: got (2, 72, 'Your coordinator stopped without answering: decide it yourself'), want (0, 0, ...)
    s.eq("toy: an empty answer is refused and not given", answer(" \n"), (1, 1, None))
    s.eq("toy: agent answer with no --body-file is a usage error", answer("", "agent", "answer", dispatch)[::2], (2, None))
    s.eq("toy: the printed command takes the answer to the worker", answer("blue, s\u00ed\n"), (0, 0, "blue, s\u00ed"))
    s.eq("toy: with no open question agent answer exits 1", answer("red\n"), (1, 1, "blue, s\u00ed"))
    code, end = toy_wait(w, env, dispatch, "--timeout", str(60 * toy.T))
    s.eq("toy: the wait after the answer ends when the worker settles", (code, end.get("state"), "commits=1" in (end.get("line") or "")), (0, "succeeded", True))

    # Red before: FAIL: toy: source_changed under a cursor: the reply line is still read: got (1, False), want (0, True)
    w, env, dispatch = toy_worker("A2", units={"A2": {"mode": "ok", "pages": 2}}, source_changed=["A2"])
    code, got = toy_wait(w, env, dispatch, "--timeout", str(60 * toy.T))
    s.eq("toy: source_changed under a cursor: the reply line is still read", (code, "commits=1" in (got.get("line") or "")), (0, True))
    s.eq("toy: source_changed under a cursor: read again from the beginning", [c["cursor"] for c in w.calls() if c["argv"][:2] == ["orchestration", "worker-read"]],
         [None, "cur-1", None, "cur-1", "cur-end"])
    # controls: what the command refuses
    for label, argv in (("an unknown role", ["start", "boss", "--brief", "<brief>"]), ("no brief", ["start", "executor"]), ("a brief that is no file", ["start", "executor", "--brief", "/no/such/brief.md"]),
                        ("an unknown size", ["start", "executor", "--size", "huge", "--brief", "<brief>"]), ("no verb", []), ("wait with no dispatch", ["wait"]), ("wait --close, which is gone", ["wait", "d-1", "--close", "term-made"])):
        fake = FakeOrca()
        code, out = agent_run(fake, {"schema": 1}, *argv)
        s.eq("control: agent %s is refused with exit 2" % label, code, 2)
        s.ok("control: agent %s starts no worker" % label, not fake.of("orchestration", "worker-start"))

# `apex plan brief --head` names the launch for the harness: the Agent tool in Claude Code, `apex agent start` anywhere else
from apex import plan_step  # noqa: E402

phase_repo = with_file({"schema": 1})
phase = os.path.join(phase_repo, ".apex", "milestones", "v1", "phases", "01-thing")
helpers.write(phase, "context.md", "# context\n")
helpers.write(phase_repo, ".apex/PROJECT.md", "# project\n")
state.append_audit(phase, "stage", detail="premortem", cwd=phase_repo)


def head_of(*vars):
    saved = dict(os.environ)
    for k in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID"):
        os.environ.pop(k, None)
    for v in vars:
        os.environ[v] = "x-1"
    try:
        return plan_step.head(phase, "premortem")
    finally:
        os.environ.clear()
        os.environ.update(saved)


for vars_, harness in ((("CLAUDE_CODE_SESSION_ID",), "Claude Code"), (("CODEX_THREAD_ID",), "Codex"), (("ANTIGRAVITY_CONVERSATION_ID",), "agy"), ((), "no harness variable"),
                       # agy started from a Claude Code terminal inherits CLAUDE_CODE_SESSION_ID: the innermost harness decides, as for the session id
                       (("CLAUDE_CODE_SESSION_ID", "ANTIGRAVITY_CONVERSATION_ID"), "agy inside Claude Code")):
    got = head_of(*vars_)
    launch = got.get("launch") or ""
    if harness == "Claude Code":
        s.ok("head's launch line in %s names the Agent tool and the agent type" % harness, "Agent tool" in launch and "apex:pre-mortem" in launch and "apex agent start" not in launch, "got %r" % launch)
    else:
        s.ok("head's launch line in %s names `apex agent start` and the role" % harness, "apex agent start pre-mortem" in launch and "Agent tool" not in launch, "got %r" % launch)
    s.ok("head in %s keeps agent, model and round" % harness, {"agent", "model", "round"} <= set(got), "got %s" % sorted(got))
# the texts an orchestrator reads say how a session without the `Agent` tool launches (they name the command; the command is tested above)
for rel in ("playbooks/orchestrating.md", "skills/premortem/SKILL.md", "skills/premortem/references/another-model.md", "skills/discuss/SKILL.md", "skills/recap/SKILL.md"):
    s.ok("%s names `apex agent start`" % rel, "apex agent start" in texts.get(rel, ""))
# a role whose configured agent is not claude is never the `Agent` tool's, even in Claude Code
other_repo = with_file({"schema": 1, "agents": {"pre-mortem": "antigravity"}, "models": {"pre-mortem": sizes("gemini-4-neon-high")}})
other_phase = os.path.join(other_repo, ".apex", "milestones", "v1", "phases", "01-thing")
helpers.write(other_phase, "context.md", "# context\n")
helpers.write(other_repo, ".apex/PROJECT.md", "# project\n")
state.append_audit(other_phase, "stage", detail="premortem", cwd=other_repo)
os.environ["CLAUDE_CODE_SESSION_ID"] = "cc-1"
try:
    other = plan_step.head(other_phase, "premortem")
finally:
    os.environ.pop("CLAUDE_CODE_SESSION_ID")
s.ok("head in Claude Code for a role configured antigravity names `apex agent start`", "apex agent start pre-mortem" in other["launch"] and other["model"] == "gemini-4-neon-high", "got %r" % other)
s.ok("control: the Agent launch line is not the worker line", head_of("CLAUDE_CODE_SESSION_ID").get("launch") != head_of("CODEX_THREAD_ID").get("launch"))

helpers.cleanup()
s.done()
