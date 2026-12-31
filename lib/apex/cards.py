"""The facts of a card of the chat: what a person reads on it, worked out from the plan, the run files, the workers' reports and transcripts.

`card(kind, folder, now, words=None, limit=False, pr=None)` gives `(facts, about, missing)` for the part or phase folder `folder`, with the runs of the repository of the
current directory (the cards of a plan, a pull request and an end also read that of the documents): the facts (a key without a value is not there), the text that tells
this card from others, and one line for each finished wave that still needs words from the lead (`words`: `{"1": {"name": ..., "did": ...}}`). `Nothing` says there is
nothing to say yet, `NotTrue` that the card would be wrong or something cannot be read. `KINDS` holds every kind of card. A card never carries the text of a question or
of a run.

A part's agents are the tasks of its plan and its repairs (the units `fix*` and `resolve*`, once per run); a task tried again is one agent, its newest try counts, its
price holds every try. Runs of a close are left out, but for a finished phase. A time is the time in which at least one agent worked. A price or a time that one agent's
is not known for is left out.

The price of a finished phase is the chats bound to it where its documents are, subagents included, and its workers in both repositories.

Imports the standard library, apex.config, apex.plan, apex.state, core.gh and core.record, execute.cleanup, cost and report, and, for a pull request only,
commands.pr and commands.panel.
"""
import json
import os
import re

from apex import config, plan, state
from apex.core import gh, record
from apex.execute import cleanup, cost, report

CUT = 160  # the letters of an agent's sentence
COLUMNS = 6  # of waves, the first ones folded into one past it
ROWS, BLOCKS = 6, 5  # of the strip: the last waves, and the blocks of one row
NUMBERS = "one two three four five six seven eight nine ten eleven twelve".split()
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
HEADING = re.compile(r"###\s+([^\s:]+):\s+(\S.*)")
ENDED = ("done", "reviewed", "verdicts")  # the first word of the last line of an agent that did its work


class Nothing(Exception):
    """There is nothing to say yet."""


class NotTrue(Exception):
    """The card would be wrong, or what it says cannot be read."""


def _word(n):
    return NUMBERS[n - 1] if 1 <= n <= len(NUMBERS) else str(n)


def _count(n, noun):
    return "%d %s%s" % (n, noun, "" if n == 1 else "s")


def _time(seconds):
    minutes = max(1, int(seconds // 60))
    hours = minutes // 60
    if hours >= 48:
        return "%dd %dh" % (hours // 24, hours % 24)
    return "%dh %dm" % (hours, minutes % 60) if hours else "%dm" % minutes


def _since(now, at):
    return [_time(now - at)] if at is not None and now - at >= 60 else []


def _usd(x):
    return None if x is None else "$%.2f" % x


def _clean(d):
    return {k: v for k, v in d.items() if v not in (None, "", [])}


def _price(agents):
    """The $ of the Claude agents, or None when one of them is not known."""
    if any(a["unknown"] for a in agents):
        return None
    found = [a["usd"] for a in agents if a["usd"] is not None]
    return sum(found) if found else None


def _span(agents):
    """The time in which at least one of the agents that have begun worked, or None when one of them has no time."""
    begun = [a["span"] for a in agents if a["state"] != "todo"]
    if not begun or None in begun:
        return None
    total, end = 0, 0
    for a, b in sorted(begun):
        total += max(0, b - max(a, end))
        end = max(end, b)
    return _time(total)


def _blocks(agents):
    """At most BLOCKS of them in their order, the ones that ask or failed before the others."""
    keep = sorted(range(len(agents)), key=lambda i: (agents[i]["state"] not in ("asking", "failed"), i))[:BLOCKS]
    return [{"role": agents[i]["role"], "state": agents[i]["state"]} for i in sorted(keep)]


def _shown(a):
    length = None if a["span"] is None else _time(a["span"][1] - a["span"][0])
    return _clean(dict({k: a[k] for k in ("role", "state", "title", "did", "commits")}, time=length, price=_usd(a["usd"])))


def _folded(columns):
    if len(columns) <= COLUMNS:
        return columns
    head = columns[:len(columns) - COLUMNS + 1]
    agents = [a for c in head for a in c["agents"]]
    one = _column(None, agents, "Waves %d to %d" % (head[0]["n"], head[-1]["n"]), "%s agents. A click shows them." % _word(len(agents)).capitalize())
    one["fold"] = [len(c["agents"]) for c in head]
    return [one] + columns[len(head):]


def _column(label, agents, name, said, n=None, over=False):
    """One column of waves; `said` stands for a column that is done, else what its agents do now. It is done when they all are, or, when `over` says that a later
    one did the work, when none is still at work."""
    states = {a["state"] for a in agents}
    busy = states & {"working", "asking"}
    done = states == {"done"} or over and not busy
    if not done:
        said = "Still to come." if states == {"todo"} else None if states & {"failed", "stopped"} and not busy else "At work now."
    return {"n": n, "label": label, "agents": agents, "name": name, "said": said, "done": done}


def _runs_dir(top):
    return os.path.join(config.apex_dir(top), "runs")


def _tops(folder):
    """The repository where the command is typed and the one that holds the documents of `folder`, each once."""
    found = {}
    for top in (os.getcwd(), folder):
        found.setdefault(os.path.normcase(os.path.realpath(_runs_dir(top))), top)
    return list(found.values())


def _runs(tops, folder):
    """`[(run, state, top)]` of the runs of `folder` in the repositories `tops`, oldest first."""
    found = [(name, st, top) for top in tops for name, st in state.run_states(_runs_dir(top), folder)]
    return sorted(found, key=lambda r: r[1].get("started") or 0)


def _closes(tops, folder):
    """Those of `_runs` that are a close of `folder` itself."""
    return [r for r in _runs(tops, folder) if (r[1].get("args") or {}).get("from") == "close" and state.plan_path(r[1]["part_dir"]) == state.plan_path(folder)]


def _tasks(folder):
    return plan.load_plan(state.phase_paths(folder)["plan"], "plan.md")["tasks"]


def _named(text):
    """A name taken from a heading, a title or a folder, as it stands on a card."""
    text = text.replace("`", "")
    return text[:1].upper() + text[1:]


def _heading(folder):
    """(what a title calls the folder, the line under it): a part is its number with its name under it, a phase its name."""
    folder = os.path.normpath(folder)
    base, parent = os.path.basename(folder), os.path.dirname(folder)
    name = _named(re.sub(r"^\d+(\.\d+)*-", "", base).replace("-", " "))
    if os.path.basename(parent) == "phases":
        return name, None
    try:
        tasks = _tasks(parent)
    except plan.PlanError:
        tasks = []  # the name of the folder says it
    return base.split("-", 1)[0], next((_named(t["title"]) for t in tasks if t.get("subphase") == base and t.get("title")), name)


def _name(folder):
    head, name = _heading(folder)
    return name or head


def _strip(build, reviews=(), repairs=()):
    rows = [_blocks([a for a in build if a["wave"] == n]) for n in sorted({a["wave"] for a in build})][-ROWS:]
    return rows + [_blocks(group) for group in (reviews, repairs) if group]


def _facts(kind, folder, title, about, **facts):
    """(the facts, what tells this card from others)."""
    mark = {"plan": "waits", "ask": "waits", "look": "waits", "merge": "waits", "fail": "failed", "stop": "failed"}.get(kind)
    return _clean(dict(facts, kind=kind, mark=mark, title=title)), json.dumps([state.plan_path(folder)] + about, sort_keys=True)


class _Part:
    def __init__(self, folder, now, tops=None, close=False, tasks=None, runs=None):
        """The runs of `folder` in `tops` (default: the current directory), with those of a close when `close`. `tasks` stands for the plan's, `runs` (of `_runs`) for
        all of the above."""
        self.folder, self.now = folder, now
        found = runs or [r for r in _runs(tops or [os.getcwd()], folder) if close or (r[1].get("args") or {}).get("from") != "close"]
        if not found:
            raise NotTrue("no run of %s" % folder)
        self.runs, self.tops = [(name, st) for name, st, _ in found], {name: top for name, _, top in found}
        self.name, self.newest = self.runs[-1]
        self.tasks, self.headings = tasks, {}
        if tasks is None:
            path = state.phase_paths(folder)["plan"]
            self.tasks = _tasks(folder)
            self.headings = dict(m.groups() for text, code in plan.sections(path)[0] if not code and (m := HEADING.match(text)))
        self.projects = cost.projects_dir()
        self._agents()

    # ---- the agents ------------------------------------------------------------------------------------------------------------
    def _agents(self):
        ids = {t["id"] for t in self.tasks}
        tries = {}  # (role, run or None, unit) -> [(run, state, worker)], oldest first
        for name, st in self.runs:
            for w in sorted((st.get("workers") or {}).values(), key=lambda w: (w.get("attempt") or 1, w.get("started") or 0)):
                unit = w["unit"]
                if unit in ids:
                    key = ("build", None, unit)
                elif unit.startswith(("fix", "resolve")):
                    key = ("fix", name, unit)
                elif cost._role(unit) not in (None, "executor"):
                    key = ("review", name, unit)
                else:
                    continue
                tries.setdefault(key, []).append((name, st, w))
        done = set((self.newest.get("args") or {}).get("done") or [])
        self.build = []
        for t in self.tasks:
            title = _named(t.get("title") or self.headings.get(t["id"]) or t["id"])
            got = tries.get(("build", None, t["id"]))
            if got:
                agent = self._agent("build", title, got)
                if t["id"] in done and got[-1][0] != self.name:  # it failed once and the newest run found it on the branch
                    agent["state"] = "done"
            else:
                on_branch = t["id"] in done
                agent = {"role": "build", "state": "done" if on_branch else "todo", "title": title, "did": None, "span": None, "commits": None,
                         "usd": None, "unknown": on_branch}
            self.build.append(dict(agent, wave=t["wave"]))
        order = [name for name, _ in self.runs]
        self.repairs, self.reviews, counted = [], [], {}
        for key, got in sorted(tries.items(), key=lambda kv: (order.index(kv[1][0][0]), kv[1][0][2].get("started") or 0)):
            role, _, unit = key
            if role == "review":
                self.reviews.append(self._agent(role, unit, got))
            elif role == "fix":
                if unit.startswith("resolve"):
                    title = "A conflict between two branches"
                else:
                    kind = "review" if (got[-1][1].get("args") or {}).get("fix") else "checks"
                    n = counted[kind] = counted.get(kind, 0) + 1
                    title = "After the %s %s" % (ORDINALS[min(n, len(ORDINALS)) - 1], kind)
                self.repairs.append(self._agent(role, title, got))

    def _agent(self, role, title, tries):
        name, st, w = tries[-1]
        line = str(w.get("line") or "")
        asked = None
        if w.get("released"):
            what = "done" if line.split(" ", 1)[0] in ENDED else "failed"
        elif not cleanup.running(self.tops[name], st):
            what = "stopped"
        elif w.get("asking") and self._open(st, w):
            what, asked = "asking", w.get("ask_since") or w["asking"]
        else:
            what = "working"
        file = report.recorded_file(self.tops[name], name, w["unit"], "")
        if what in ("working", "asking"):
            end = self.now
        elif what == "stopped":
            end = self._written(name)
        else:
            end = os.path.getmtime(file) if os.path.isfile(file) else None
        start = w.get("started")
        said = None
        if what == "done" and os.path.isfile(file):
            data = report.read_report_json(file)
            said = data.get("did") if isinstance(data, dict) else None
        commits = re.search(r"\bcommits=(\d+)", line)
        usd, claude, unknown = self._cost(tries)
        return {"role": role, "state": what, "title": title, "did": " ".join(said.split())[:CUT] if isinstance(said, str) else None,
                "span": (start, max(start, end)) if start is not None and end is not None else None,
                "commits": _count(int(commits.group(1)), "commit") if commits and int(commits.group(1)) else None,
                "usd": usd if claude and not unknown else None, "unknown": unknown, "asked": asked, "questions": self._open(st, w) if asked else []}

    def _cost(self, tries):
        """($, whether a Claude agent worked, whether one of its tries cannot be priced) over all tries, a folder once per run."""
        usd, claude, seen = 0.0, False, set()
        for name, st, w in tries:
            if w.get("agent") != "claude" or (name, w.get("worktree")) in seen:
                continue
            claude = True
            seen.add((name, w.get("worktree")))
            tokens = cost._folder_tokens(self.projects, w["worktree"], *cost.window(_runs_dir(self.tops[name]), name, st)) if w.get("worktree") else None
            prices = [cost.price(model, t) for model, t in (tokens or {}).items()]
            if tokens is None or None in prices:
                return None, True, True
            usd += sum(prices)
        return usd, claude, False

    def _open(self, st, w):
        """The ids of the questions of this worker's dispatch that have neither an answer nor a refusal."""
        return sorted(k for k, r in (st.get("relay") or {}).items() if r.get("dispatch") == w.get("dispatch") and not r.get("answer") and not r.get("refused"))

    def _written(self, run):
        return os.path.getmtime(os.path.join(_runs_dir(self.tops[run]), run, "state.json"))

    # ---- what the cards hold ---------------------------------------------------------------------------------------------------
    def agents(self):
        return self.build + self.repairs

    def waves(self, words, built=False):
        """(the columns of the waves of the plan, the column of the repairs or None, the lines that ask for words). On a `built` part a repair that failed was made
        good later."""
        columns, missing = [], []
        for n in sorted({a["wave"] for a in self.build}):
            agents = [a for a in self.build if a["wave"] == n]
            done = all(a["state"] == "done" for a in agents)
            if len(agents) == 1:
                name, said = agents[0]["title"], agents[0]["did"]
            else:
                given = words.get(str(n)) if done else None
                if isinstance(given, dict) and isinstance(given.get("name"), str) and isinstance(given.get("did"), str):
                    name, said = given["name"], given["did"]
                else:
                    name, said = ", ".join(a["title"] for a in agents), None
                    if done:
                        missing.append("wave %d needs a name and a sentence. Its tasks: %s" % (
                            n, " | ".join("%s: %s" % (a["title"], a["did"]) if a["did"] else a["title"] for a in agents)))
            columns.append(_column("Wave %d" % n, agents, name, said, n))
        repairs = None
        if self.repairs:
            n = len(self.repairs)
            repairs = _column("Repair", self.repairs, "%s repair%s" % (_word(n).capitalize(), "" if n == 1 else "s"),
                              self.repairs[0]["did"] if n == 1 else "What the checks and reviews found.", over=built)
        return columns, repairs, missing

    def facts_of(self, columns):
        return [_clean({"label": c["label"], "name": c["name"], "said": c["said"], "time": _span(c["agents"]), "price": _usd(_price(c["agents"])),
                        "opens": c["done"] or None, "fold": c.get("fold"), "agents": [_shown(a) for a in c["agents"]]}) for c in _folded(columns)]

    def strip(self):
        return _strip(self.build, self.reviews, self.repairs)

    def begun(self):
        """The agents that have begun, with the reviews."""
        return [a for a in self.agents() + self.reviews if a["state"] != "todo"]

    def totals(self):
        """(the nums "N agents" and the time, the price) of the part, over the agents that have begun."""
        begun = [a for a in self.agents() if a["state"] != "todo"]
        length = _span(begun)
        return [_count(len(begun), "agent")] + ([length] if length else []), _usd(_price(begun + self.reviews))

    def done(self):
        if self.newest.get("state") != "done":
            raise NotTrue("the newest run %s did not end done" % self.name)


def _waves(folder, now, words, limit, pr):
    part = _Part(folder, now)
    columns, repairs, missing = part.waves(words)
    done = [c["n"] for c in columns if c["done"]]
    if not done or len(done) == len(columns):
        raise Nothing("%s wave of %s is done" % ("every" if done else "no", folder))
    head, name = _heading(folder)
    nums, price = part.totals()
    title = "%s, %s of %s waves done" % (head, _word(len(done)), _word(len(columns)))
    facts, about = _facts("waves", folder, title, [done, words], sub=name, nums=nums, price=price, waves=part.facts_of(columns + ([repairs] if repairs else [])))
    return facts, about, missing


def _whole(kind, folder, now, words):
    """`built` and `look`: a part whose newest run ended done."""
    part = _Part(folder, now)
    part.done()
    head, name = _heading(folder)
    nums, price = part.totals()
    about = [[n for n, _ in part.runs], words]
    if kind == "look":
        return _facts(kind, folder, "%s is ready to look at" % head, about, sub=name, nums=nums, price=price, strip=part.strip()) + ([],)
    columns, repairs, missing = part.waves(words, built=True)
    facts, about = _facts(kind, folder, "%s is built" % head, about, sub=name, nums=nums, price=price, waves=part.facts_of(columns + ([repairs] if repairs else [])))
    return facts, about, missing


def _built(folder, now, words, limit, pr):
    return _whole("built", folder, now, words)


def _look(folder, now, words, limit, pr):
    return _whole("look", folder, now, words)


def _ask(folder, now, words, limit, pr):
    part = _Part(folder, now)
    askers = [a for a in part.agents() if a["state"] == "asking"]
    if not askers:
        raise NotTrue("no question of %s is open" % folder)
    last = max(askers, key=lambda a: a["asked"])
    others = ", the others go on" if any(a["state"] == "working" for a in part.agents()) else ""
    ids = sorted(q for a in askers for q in a["questions"])
    return _facts("ask", folder, "%s has a question" % _heading(folder)[0], [ids], sub=last["title"] + others, nums=_since(now, last["asked"]), strip=part.strip()) + ([],)


def _fail(folder, now, words, limit, pr):
    part = _Part(folder, now)
    if part.newest.get("state") not in ("failed", "needs-owner"):
        raise NotTrue("the newest run %s did not fail" % part.name)
    why = str((part.newest.get("result") or {}).get("why") or "")  # read for its first words alone: no other text of a run goes on a card
    sub = None
    if why.startswith("mechanical limit exhausted"):
        merges = list(cost._steps(_runs_dir(part.tops[part.name]), part.name, "integrate"))
        fixes = len({w["unit"] for w in (part.newest.get("workers") or {}).values() if w["unit"].startswith("fix")})
        if fixes and not (merges and merges[-1]["result"].get("conflict")):
            sub = "The checks are still red after %s repair%s" % (_word(fixes), "" if fixes == 1 else "s")
    elif why.startswith("rounds exhausted"):
        sub = "Its repairs are used up"
    return _facts("fail", folder, "%s needs you" % _heading(folder)[0], [[n for n, _ in part.runs], words], sub=sub,
                     nums=_since(now, part._written(part.name)), strip=part.strip()) + ([],)


def _stop(folder, now, words, limit, pr):
    part = _Part(folder, now)
    if part.newest.get("state") != "active" or cleanup.running(part.tops[part.name], part.newest):
        raise NotTrue("the newest run %s was not cut" % part.name)
    at = part._written(part.name)
    return _facts("stop", folder, "The run stopped", [[n for n, _ in part.runs], words, at], sub="Usage limit" if limit else None,
                     nums=_since(now, at), strip=part.strip()) + ([],)


def _subphases(folder):
    return [str(p) for p in state.subphases(folder) if state.last_stage(p) != "cancelled"]


def _number(folder):
    """The last number of a part: 2 of `07.2-loop`."""
    return str(int(os.path.basename(folder).split("-", 1)[0].split(".")[-1]))


def _plan(folder, now, words, limit, pr):
    subs = _subphases(folder)
    plans = [(f, _tasks(f)) for f in subs or [folder]]
    parts = [{"n": _number(f), "name": _name(f), "line": _count(len(tasks), "task"),
              "strip": _strip([{"role": "build", "state": "todo", "wave": t["wave"]} for t in tasks])} for f, tasks in plans if subs]
    nums = ([_count(len(subs), "part")] if subs else []) + [_count(sum(len(tasks) for _, tasks in plans), "task")]
    return _facts("plan", folder, "The plan is ready", [[tasks for _, tasks in plans]], sub=_name(folder), nums=nums, parts=parts) + ([],)


def _pull(number):
    """The facts of the pull request `number`, as `apex pr status` reads them."""
    from apex.commands import pr  # only a card of a pull request needs it
    if number is None:
        raise NotTrue("the card of a pull request needs --pr N")
    try:
        return pr.read(number)
    except (gh.GhError, pr.NotFound) as e:
        raise NotTrue("pull request #%d cannot be read: %s" % (number, e))


def _merge(folder, now, words, limit, pr):
    from apex.commands import panel, pr as pr_facts  # panel: the one rule of when a merge is the owner's to do
    got = _pull(pr)
    if not panel._pr_view({}, got)["can_merge"]:
        raise NotTrue("#%d does not wait for your merge" % pr)
    # every check, as the sidebar counts them: `checks` has only those that a merge needs
    passed = sum(word in ("passed", "neutral", "skipped") for name, _, word in got["rows"] if name != pr_facts.GATE)
    return _facts("merge", folder, "#%d waits for your merge" % pr, [pr, got["head"]], sub=_name(folder),
                  nums=[_count(passed, "check") + " passed"] if passed else [], ticks={"count": min(passed, 24), "tone": "plain"} if passed else None) + ([],)


def _readers(tops, folder):
    """Who read the change in the first pass of the newest close of `folder`: ["two reviewers", "Gemini"], or nothing."""
    closes = _closes(tops, folder)
    seats = {}
    for w in sorted((closes[-1][1].get("workers") or {}).values() if closes else [], key=lambda w: w.get("attempt") or 1):
        if w["unit"] in ("r1", "r1-review", "r1-sec"):
            seats[w["unit"]] = w
    claude, google = 0, False
    for w in seats.values():
        if not w.get("released") or str(w.get("line") or "").split(" ", 1)[0] not in ENDED:
            continue
        maker = record.family(w.get("model"))
        if maker == "gemini" or (maker is None and w.get("agent") == "antigravity"):
            google = True
        else:
            claude += w.get("agent") == "claude"
    return (["%s reviewer%s" % (_word(claude), "" if claude == 1 else "s")] if claude else []) + (["Gemini"] if google else [])


def _merged(folder, now, words, limit, pr):
    got = _pull(pr)
    if got["state"] != "merged":
        raise NotTrue("#%d is not merged" % pr)
    tops = _tops(folder)
    readers = _readers(tops, folder)
    totals = [cost.findings_cost(_runs_dir(top), folder)["total"] for top in tops]
    found, fixed = sum(t["found"] for t in totals), sum(t["fixed"] for t in totals)
    return _facts("merged", folder, "%s is merged" % _heading(folder)[0], [pr, got["head"]],
                  sub="#%d%s" % (pr, ", read by " + " and ".join(readers) if readers else ""),
                  nums=["%d of %s repaired" % (fixed, _count(found, "finding"))] if fixed else []) + ([],)


def _goals(tops, folder):
    rows = {}
    for name, _, top in reversed(_closes(tops, folder)):  # the newest close that judged them
        for step in cost._steps(_runs_dir(top), name, "findings"):
            rows.update({c["id"]: c for c in step["result"].get("criteria") or [] if isinstance(c, dict) and "id" in c})
        if rows:
            met = sum(c.get("met") == "yes" for c in rows.values())
            return "%s %d goals are met" % ("All" if met == len(rows) else "%d of" % met, len(rows))
    return _count(len(plan.load_plan(state.phase_paths(folder)["plan"], "plan.md")["criteria"]), "goal")


def _workers(tops, folder):
    """The $ of the Claude workers of `folder`, added as `apex wave cost` adds them (0 with none), or None when one is not known."""
    usd = 0.0
    for top in tops:
        for role in cost.workers_cost(_runs_dir(top), folder)["roles"].values():
            if role["found"] < role["looked"] or role["unpriced"]:
                return None
            usd += role["usd"]
    return usd


def _chats(folder):
    """The $ of the chats bound to the phase where its documents are, subagents included, or None when there is none or one is not known. The chat that types the
    command counts only when it is bound."""
    got = cost.orchestrator_cost(state.sessions_dir(folder), os.path.relpath(folder, str(state.plan_root(folder).parent)), str(state.phase_paths(folder)["audit"]))
    if got is None or got["looked"] > len(got["sessions"]):
        return None
    prices = [cost.price(model, t) for tokens in [got["tokens"]] + [a["tokens"] for a in got["subagents"].values()] for model, t in tokens.items()]
    return None if None in prices else sum(prices)


def _closed_pr(folder):
    """`#N` of the pull request the `closed` row of the folder's audit names, or None."""
    rows = state.read_rows(str(state.phase_paths(folder)["audit"]))
    detail = next((r.get("detail", "") for r in reversed(rows) if r.get("kind") == "stage" and r.get("detail", "").split(" ", 1)[0] == "closed"), "")
    got = re.search(r"\bPR \S*/pull/(\d+)", detail)
    return "#" + got.group(1) if got else None


def _finished(folder, now, words, limit, pr):
    if state.last_stage(folder) != "closed":
        raise NotTrue("%s is not closed" % folder)
    tops, subs = _tops(folder), _subphases(folder)
    parts, agents, whole = [], [], True
    for f in subs or [folder]:
        if not _runs(tops, f):
            whole = False  # built somewhere else: nothing of the phase can be added up
            parts += [{"n": _number(f), "name": _name(f)}] if subs else []
            continue
        part = _Part(f, now, tops, close=True)
        agents += part.begun()
        if subs:
            line = "  ".join(x for x in (_closed_pr(f), _usd(_workers(tops, f) or None)) if x)
            parts.append(_clean({"n": _number(f), "name": _name(f), "line": line, "strip": part.strip()}))
    nums, price = [], None
    if whole:
        closes = _closes(tops, folder) if subs else []  # the review and repairs of the phase as one; the runs of its parts are counted above
        if closes:
            agents += _Part(folder, now, tops, tasks=[], runs=closes).begun()
        length = _span(agents)
        nums = [_count(len(agents), "agent")] + ([length] if length else [])
        chats, workers = _chats(folder), _workers(tops, folder)
        price = None if chats is None or workers is None else _usd(chats + workers)
    return _facts("finished", folder, "%s is finished" % _name(folder), [], sub=_goals(tops, folder), nums=nums, price=price, parts=parts) + ([],)


def _heal(folder, now, words, limit, pr):
    if state.heal_open(folder):
        raise NotTrue("%s is not closed" % folder)
    folder = os.path.normpath(folder)
    number = os.path.basename(folder).split("-", 1)[0]
    branch = "apex/%s-heal-%s-" % (os.path.basename(os.path.dirname(os.path.dirname(folder))), number)
    documents = os.path.realpath(_runs_dir(folder))
    pieces = set()
    for top in _tops(folder):
        own = os.path.realpath(_runs_dir(top)) == documents  # another repository may have a heal of this number
        for _, st in state.run_states(_runs_dir(top)):
            part = (st or {}).get("part_dir")
            if isinstance(part, str) and (state.part_in(part, folder) or (own and str(st.get("branch")).startswith(branch))):
                got = re.match(r"\d+(\.\d+)?", os.path.basename(os.path.normpath(part)))
                pieces |= {got.group(0)} if got else set()
    with open(os.path.join(folder, "status.md"), encoding="utf-8-sig", errors="replace") as f:
        line = re.search(r"(?m)^Pull requests:(.*)$", f.read())
    repairs = len([x for x in line.group(1).split(",") if x.strip()]) if line else 0
    nums = ([_count(len(pieces), "piece")] if pieces else []) + ([_count(repairs, "repair")] if repairs else [])
    return _facts("heal", folder, "The clean-up is finished", [], sub="Heal " + number, nums=nums,
                  ticks={"count": min(len(pieces), 24), "tone": "good"} if pieces else None) + ([],)


KINDS = {"waves": _waves, "built": _built, "merged": _merged, "finished": _finished, "heal": _heal, "plan": _plan,
         "ask": _ask, "look": _look, "merge": _merge, "fail": _fail, "stop": _stop}


def card(kind, folder, now, words=None, limit=False, pr=None):
    """`(facts, about, missing)` of the card `kind` of `folder` at the time `now`; see the module's text."""
    try:
        return KINDS[kind](str(folder), now, words or {}, limit, pr)
    except (OSError, config.ConfigError, state.StateError, plan.PlanError) as e:
        raise NotTrue(str(e))
