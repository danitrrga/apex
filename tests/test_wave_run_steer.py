#!/usr/bin/env python3
"""`apex wave run`, part steer of test_wave_run.py: orchestrator steering (`--orchestrator`: questions, replies, stall notices) (lib/apex/commands/wave.py, execute/run.py, execute/orca.py, execute/cleanup.py).

The toy world, its fake `orca` and the helpers are wave_run_world.py's; the rest of what the former single file said:

The command runs against a fake `orca` (tests/fake_orca.py) on a PATH of its own, which records every call with the Orca variables it
carried, refuses `worker-release` of a dispatch that is not settled (`dispatch_inactive`, as Orca does) and the creation flags beside
`--worktree path:`, and plays each worker at `worker-start`: it commits in the worktree and writes its report as an executor does. The
toy repos are test_wave_prepare.py's. Nothing here reads the real HOME, the real Orca or a real project.

Seen red before the code existed (python3 tests/test_wave_run.py, first lines; `apex wave run` was not a verb):
  FAIL: loop: exit: got 2, want 0 (stderr 'apex wave: unknown verb: run' ...)
  FAIL: loop: stdout is the result line: got '', want 'run <id> done: ...'

Orchestrator steering (`--orchestrator`; case_steer*; Orca 1.4.273 live probe), seen red on the code before it, each case's docstring has its lines:
  FAIL: a question reaches the orchestrator once -> 0 sends over many ticks: got 0, want 1
  FAIL: lines: the run is done -> usage: apex wave run --part-dir D ...
  FAIL: unreachable: needs-owner naming the address, exit 3 -> exit 2, got ''

Visible runs (case_own_terminal, case_fenced), seen red on the code before them (the first lines):
  FAIL: own terminal (success): no terminal was created -> got ['term_8']: got ['term_8'], want []
  FAIL: own terminal (success): run-create names the terminal of the environment: got ['term_8'], want ['term_ext']
  FAIL: fenced: the run stops needs-owner naming its closed terminal: got '... run <id> failed: orca: orca orchestration worker-start failed (exit 1): consumer_fenced: ...'
  FAIL: fenced: exit 3 -> exit 1: got 1, want 3
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
from test_wave_prepare import task  # noqa: E402
from wave_run_world import (NEW_ORCH, ORCH, ROOT, STEER_LIMIT, T, WORLDS, WORLDS_LOCK, finish_run, kill_group, line_of, orchestra, sent, start_run, units, wait_for, world)  # noqa: E402
from apex import sysutil  # noqa: E402
from apex.execute import orca as orca_mod  # noqa: E402

s = helpers.Suite()


def status_id(w, words):
    """The id Orca gave the run's status message to the orchestrator whose subject holds `words`, or None."""
    return next((c.get("message") for c in w.calls() if c.get("send") and c["send"]["to"] == ORCH and words in (c["send"]["subject"] or "") and not c.get("refused")), None)


def run_replies(w):
    """The replies Orca delivered to a worker's question: [{id, from, body, retry}] in order (a replayed `--retry-request` delivers nothing; the orchestrator's own reply goes
    to the run's message, not a question)."""
    return [c["reply"] for c in w.calls() if c.get("reply") and c.get("delivered")]


def ask_world(units_, **behave):
    return world(tasks=[task(u, 1, ["src/%s.py" % u.lower()]) for u in units_], cap=len(units_), behave=dict({"units": units_}, **behave))


def events(w):
    try:
        return w.state(w.runs()[0]).get("events") or [] if w.runs() else []
    except (OSError, ValueError):
        return []


def case_reply_retried(root, S):
    """The run's reply is asked again through a transient fault with one `--retry-request` id, so a reply whose answer was lost replays instead of reaching the worker twice
    (S1, O2: review round 1 of PR 15). Orca answers the first reply `runtime_unavailable` (nothing delivered) and loses the answer of the second (delivered).
    Seen red on the code before (one attempt, no retry id): FAIL: retried: the worker got the answer once -> []
    and with an id that is no UUID, which Orca 1.4.311 refuses (`--retry-request must be the UUID Orca reported for the original request`): the same line"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour?"}}, reply_down=1, reply_lost=1)
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("retried: the run is done", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    given = run_replies(w)
    S.ok("retried: the worker got the answer once -> %s" % given, len(given) == 1 and given[0]["body"] == "blue\n")
    tries = [c["reply"].get("retry") for c in w.calls() if c.get("reply") and c["reply"]["from"]]
    S.ok("retried: three calls, one retry id -> %s" % tries, len(tries) == 3 and len(set(tries)) == 1 and bool(tries[0]))
    if m:
        S.ok("retried: the retry id was saved before the reply", all(v.get("giving") == tries[0] for v in w.state(m.group(1))["relay"].values()))


def case_reply_refused(root, S):
    """A reply Orca refuses for good leaves the question unanswered in the state and is told to the orchestrator, never a silent park (S7, O7).
    Seen red on the code before: FAIL: refused: the orchestrator is told the answer was not given -> []
    and while the refused reply was not kept: FAIL: refused: the one reply is not noted as a second answer: got ["a second answer to T1 ctx_1 was not given: the run's reply was refused"], want []"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour?"}}, reply_fail="the question is gone")
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue")
    def refused():  # the run saves it after the notice is sent, so the state is what is waited for
        try:
            return any(v.get("refused") for v in w.state(w.runs()[0]).get("relay", {}).values())
        except (OSError, ValueError, IndexError):
            return False
    wait_for(lambda: refused() or p.poll() is not None)
    told = [x for x in sent(w, ORCH) if "the answer did not arrive" in x["subject"]]
    S.ok("refused: the orchestrator is told the answer was not given -> %s" % [x["subject"] for x in told], len(told) == 1 and "the question is gone" in told[0]["body"])
    run = w.runs()[0] if w.runs() else ""
    rel = (w.state(run).get("relay") or {}) if run else {}
    S.ok("refused: the question stays unanswered, the refusal kept -> %s" % rel, bool(rel) and all(v.get("answer") is None and v.get("refused") for v in rel.values()))
    S.eq("refused: nothing was delivered", run_replies(w), [])
    reads = lambda: len([c for c in w.calls() if "status" in (c.get("check", {}).get("types") or "")])
    seen = reads()
    wait_for(lambda: reads() >= seen + 2 or p.poll() is not None)  # a whole read of the inbox after the refusal, the reply still unread
    S.eq("refused: the one reply is not noted as a second answer", [e for e in events(w) if "second answer" in e], [])
    kill_group(p)


def case_answer_matching(root, S):
    """Two workers ask; an unthreaded `Re:` of T1's subject arrives while both wait (it is not an answer), then the
    orchestrator answers T2 first and T1 after. Each worker gets its own answer once (O1, S9, O3: review round 1 of PR 15).
    Seen red on the code before (the subject alone matched): FAIL: matching: each worker got its own answer -> {'T1': 'stray\n', 'T2': 'green\n'}"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour for one?"}, "T2": {"mode": "ask", "question": "which colour for two?"}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: (status_id(w, "for one?") and status_id(w, "for two?")) or p.poll() is not None)
    one = next((c["send"]["subject"] for c in w.calls() if c.get("send") and "for one?" in (c["send"]["subject"] or "")), "")
    run = w.runs()[0] if w.runs() else ""
    orca_run = (w.state(run) or {}).get("orca_run") if run else None
    orchestra(w, "orchestration", "send", "--to", "run:%s" % orca_run, "--type", "status", "--subject", "Re: " + one, "--body", "stray")
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "for two?")), "--body", "green")
    wait_for(lambda: len(run_replies(w)) >= 1 or p.poll() is not None)
    time.sleep(0.5 * T)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "for one?")), "--body", "red")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("matching: the run is done", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    got = {d["unit"]: d.get("answered") for d in w.dispatches().values()}
    S.eq("matching: each worker got its own answer -> %s" % got, got, {"T1": "red\n", "T2": "green\n"})
    S.eq("matching: one delivery each", sorted(x["body"] for x in run_replies(w)), ["green\n", "red\n"])


def case_answer_is_a_reply(root, S):
    """An answer is a reply on the run's message: a `status` with no `thread_id` is not given to the worker, though its subject is `Re: <the run's>` and one question waits.
    It is noted once, with what an answer is. Control: the same words as a reply are given."""
    from apex.execute import orca as orca_m
    saved = {k: getattr(orca_m, k) for k in ("peek_answers", "show", "reply")}
    try:
        folder = helpers.mkdtemp("apex-relay-")
        entry = {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "text": "which?", "answer": None}
        mail = {"id": "a_1", "type": "status", "subject": "Re: [p T1 dispatch:ctx_1] which?", "body": "blue"}
        given = []
        orca_m.show = lambda d, retry=True: {"state": "running"}
        orca_m.reply = lambda term, q, path, req: given.append(q)
        for thread, want in ((None, []), ("s_1", ["q_1"])):
            del given[:]
            orca_m.peek_answers = lambda term, run, t=thread: [dict(mail, thread_id=t)]
            r = bare_run(folder, relay={"s_1": dict(entry, subject=mail["subject"][4:])})
            r.relay()
            S.eq("answer: thread %s: what was given" % thread, (given, bool(r.st["relay"]["s_1"]["answer"])), (want, bool(want)))
            if thread is None:
                r.relay()
                notes = [x for x in r.st.get("events") or [] if "reply to the run's message" in x]
                S.ok("answer: a message with no thread is noted once, with what an answer is -> %s" % r.st.get("events"), len(notes) == 1)
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_answer_sender(root, S):
    """An answer is a reply from somebody other than the run's own workers: a reply sent as the asker's terminal, a sibling's terminal or a sibling's `dispatch:` name is noted
    once and not given, and the question goes on waiting. The orchestrator answers from a chat, or, as a dispatched worker of another run, from a `structworker_` handle."""
    for label, other in (("chat", None), ("worker of another run", "structworker_9999")):
        w = ask_world({"T1": {"mode": "ask", "question": "which colour?"}, "T2": "later"})
        p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
        wait_for(lambda: (status_id(w, "which colour?") and len(units(w)) == 2) or p.poll() is not None)
        by_unit = {d["unit"]: (did, d["terminal"]) for did, d in w.dispatches().items()}
        env = w.env()
        for k in ("ORCA_AGENT_SESSION_ID", "ORCA_AGENT_SESSION_SPAWN_TOKEN", "ORCA_STRUCTURED_SESSION"):  # a reply sent as a handle carries no chat session
            env.pop(k)

        def answer(handle, body):
            return subprocess.run([os.path.join(w.bin, "orca"), "orchestration", "reply", "--from", handle, "--id", str(status_id(w, "which colour?")), "--body", body, "--json"],
                                  env=env, capture_output=True, text=True, timeout=60)

        def noted():
            return [x for x in events(w) if "from a worker of this run" in x]
        for handle, body in ((by_unit["T1"][1], "own"), (by_unit["T2"][1], "sibling"), ("dispatch:" + by_unit["T2"][0], "sibling's dispatch")):
            answer(handle, body)
        wait_for(lambda: len(noted()) >= 3 or run_replies(w) or p.poll() is not None)
        time.sleep(0.5 * T)  # more ticks with the three still unread
        S.eq("sender (%s): no reply of a worker is given" % label, [x["body"] for x in run_replies(w)], [])
        S.eq("sender (%s): each is noted once" % label, len(noted()), 3)
        if other:
            answer(other, "green")
        else:
            orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "green")
        wait_for(lambda: run_replies(w) or p.poll() is not None)
        helpers.write(w.dir, "go-T2", "")
        r = finish_run(p, timeout=120 * T)
        S.ok("sender (%s): the run is done" % label, bool(line_of(r)) and line_of(r).group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
        S.eq("sender (%s): the orchestrator's answer is the one given" % label, [x["body"] for x in run_replies(w)], ["green\n"])


def case_sender_reopened(root, S):
    """Every dispatch a worker has had, and the terminal Orca names for each, is a name of that worker: a reply sent under one of them is no answer. A tick with no reply
    to judge asks Orca nothing."""
    from types import SimpleNamespace
    from apex.execute import orca as orca_m
    saved = {k: getattr(orca_m, k) for k in ("peek_answers", "show", "reply")}
    try:
        terminals = {"ctx_1": "structworker_1", "ctx_2": "structworker_2"}
        asked = []
        orca_m.show = lambda d, retry=True: asked.append(d) or {"state": "running", "terminal": terminals[d]}
        for how in ("unpause", "repair"):
            mail, given = [], []
            orca_m.peek_answers = lambda term, run: list(mail)
            orca_m.reply = lambda *a: given.append(a[1])
            rec = {"unit": "T1", "dispatch": "ctx_1", "released": False, "line": "done"}
            entry = {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "subject": "which?", "text": "which?", "answer": None}
            r = bare_run(helpers.mkdtemp("apex-reopened-"), workers={"T1/1": rec}, relay={"s_1": entry})
            r.send_on, r.signal = lambda *a: "ctx_2", None
            if how == "unpause":
                r.unpause(rec)
            else:
                r.repair(SimpleNamespace(rec=rec, replaying=False, unit="T1", best_effort=None), "note", "why")
            S.eq("reopened (%s): the worker is on its new dispatch" % how, rec["dispatch"], "ctx_2")
            for k, handle in enumerate(("dispatch:ctx_1", "structworker_1", "dispatch:ctx_2", "structworker_2")):
                mail.append({"id": "a_%d" % k, "type": "status", "subject": "Re: x", "body": "blue", "thread_id": "s_1", "from_handle": handle})
            r.relay()
            S.eq("reopened (%s): no reply under a name of the worker is an answer" % how, (given, r.st["relay"]["s_1"]["answer"]), ([], None))
            del asked[:]
            r.relay()
            S.eq("quiet tick (%s): with no reply to judge Orca is asked nothing" % how, asked, [])
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_senders_asked_once(root, S):
    """The workers' names are asked once per tick, at the first reply to be judged, however many wait. Seen red:
    FAIL: asked once: three replies judged in one tick: got ['ctx_1', 'ctx_2', 'ctx_1', 'ctx_2', 'ctx_1', 'ctx_2'], want ['ctx_1', 'ctx_2']"""
    from apex.execute import orca as orca_m
    saved = {k: getattr(orca_m, k) for k in ("peek_answers", "show")}
    try:
        asked = []
        orca_m.show = lambda d, retry=True: asked.append(d) or {"state": "running", "terminal": "structworker_" + d}
        orca_m.peek_answers = lambda term, run: [{"id": "a_%d" % k, "type": "status", "subject": "Re: x", "body": "blue", "thread_id": "s_1", "from_handle": "dispatch:ctx_1"} for k in range(3)]
        workers = {u + "/1": {"unit": u, "dispatch": d, "released": False} for u, d in (("T1", "ctx_1"), ("T2", "ctx_2"))}
        entry = {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "subject": "which?", "text": "which?", "answer": None}
        bare_run(helpers.mkdtemp("apex-once-"), workers=workers, relay={"s_1": entry}).relay()
        S.eq("asked once: three replies judged in one tick", asked, ["ctx_1", "ctx_2"])
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_sender_unnamed(root, S):
    """An unknown dispatch, an earlier one and a released worker count by their dispatch names when Orca refuses to show them, and an empty name is no name. A refusal about the
    present dispatch of a worker that is not released is raised, and the reply stays unread."""
    from apex.execute import orca as orca_m
    saved = {k: getattr(orca_m, k) for k in ("peek_answers", "show", "reply")}
    try:
        def refuses(code, only="ctx_1"):
            def show(d, retry=True):
                if d == only:
                    raise orca_m.OrcaRefused("orca worker-show failed (exit 1): %s: no" % code)
                return {"state": "running"}
            return show
        mail = []
        orca_m.peek_answers = lambda term, run: list(mail)
        orca_m.reply = lambda *a: None

        def run_of(**rec):
            del mail[:]
            entry = {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "subject": "which?", "text": "which?", "answer": None}
            return bare_run(helpers.mkdtemp("apex-unnamed-"), workers={"T1/1": dict({"unit": "T1", "dispatch": "ctx_1", "released": False}, **rec)}, relay={"s_1": entry})

        def reply_from(mid, handle):
            mail.append({"id": mid, "type": "status", "subject": "Re: x", "body": "blue", "thread_id": "s_1", "from_handle": handle})

        for label, code, rec in (("unknown dispatch", "dispatch_not_found", {}), ("released worker", "unavailable", {"released": True}),
                                 ("earlier dispatch", "unavailable", {"dispatch": "ctx_2", "earlier": ["ctx_1"]})):
            r, orca_m.show = run_of(**rec), refuses(code)
            reply_from("a_1", "dispatch:ctx_1")
            reply_from("a_2", "orchestrator")
            try:
                r.relay()
            except orca_m.OrcaError as e:
                S.ok("unnamed: %s: judged by the dispatch name -> raised %s" % (label, e), False)
                continue
            S.eq("unnamed: %s: judged by the dispatch name" % label, (r.st.get("relay_strays"), r.st["relay"]["s_1"]["answer"]), (["a_1"], "a_2"))
        r, orca_m.show = run_of(), refuses("unavailable")
        reply_from("a_1", "orchestrator")
        try:
            r.relay()
            raised = False
        except orca_m.OrcaError:
            raised = True
        S.eq("unnamed: present dispatch: raised, the reply not judged", (raised, r.st["relay"]["s_1"]["answer"], r.st.get("relay_strays")), (True, None, []))
        r, orca_m.show = run_of(), lambda d, retry=True: {"state": "running", "terminal": ""}
        reply_from("a_1", "")
        r.relay()
        S.eq("unnamed: an empty name is no name", r.st["relay"]["s_1"]["answer"], "a_1")
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_answer_unknown_dispatch(root, S):
    """A question that names no dispatch while two workers run (`dispatch:unknown`): the answer still goes to the question, which Orca routes to its asker, and is not kept under
    the unit `?` (S6, O11). Seen red on the code before: FAIL: unknown: the answer reached the asker through its question -> (None, [])"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour?", "no_payload": True}, "T2": "later"})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T), APEX_RUN_IDLE_S=str(60 * T))  # no dispatch, so no pause of the idle stop: the 0.4 s window would race the answer
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue")
    wait_for(lambda: run_replies(w) or p.poll() is not None)
    t1 = next((d for d in w.dispatches().values() if d["unit"] == "T1"), {})
    S.eq("unknown: the answer reached the asker through its question -> %s" % ((t1.get("answered"), run_replies(w)),), (t1.get("answered"), len(run_replies(w))), ("blue\n", 1))
    helpers.write(w.dir, "go-T2", "")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("unknown: the run is done", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    if m:
        S.eq("unknown: no answer kept under the unit `?`", "?" in (w.state(m.group(1)).get("qa") or {}), False)


def bare_run(folder, **st):
    """A Run with only what `relay`, `announce`, `worker_ended` and `spec` read, its state `st` (no Orca, no process)."""
    from apex.execute import run as run_mod
    r = object.__new__(run_mod.Run)
    r.st = dict({"workers": {}, "terminal": "term_1", "announced": []}, **st)
    r.folder, r.run, r.orca_run, r.orchestrator, r.ending = folder, "r-1", "run_1", ORCH, False
    return r


def case_relay_direct(root, S):
    """The relay's branches that a run reaches only on an Orca fault, checked on a bare Run with Orca's calls replaced (re-check of PR 15: R1, R2, R5, R6).
    Seen red on 31c9a54:
      FAIL: direct: a reply that failed without Orca's answer stays waiting, to be asked again under its retry id -> {... 'refused': 'orca orchestration reply: [Errno 32] Broken pipe' ...}
      FAIL: direct: a second reply to a refused question says it was refused -> ['a second answer to T1 ctx_1 was not given: the worker already had one']
      FAIL: direct: a notice whose send got no answer is not marked sent, so it is tried again -> ['k']
      FAIL: direct: an oversize question keeps its whole answer, the question cut with a marker"""
    from apex.execute import orca as orca_m, run as run_mod
    saved = {k: getattr(orca_m, k) for k in ("peek_answers", "show", "reply", "send_status", "terminal_state")}
    try:
        folder = helpers.mkdtemp("apex-relay-")
        entry = {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "subject": "[p T1 dispatch:ctx_1] which?", "text": "which?", "answer": None}
        orca_m.peek_answers = lambda term, run: [{"id": "a_1", "type": "status", "subject": "Re: x", "body": "blue", "thread_id": "s_1"}]
        orca_m.show = lambda d, retry=True: {"state": "running"}
        orca_m.terminal_state = lambda h: "alive"
        orca_m.send_status = lambda *a, **k: "msg_x"  # no real Orca is ever asked

        def broken(*a):
            raise orca_m.OrcaError("orca orchestration reply: [Errno 32] Broken pipe")
        orca_m.reply = broken
        r = bare_run(folder, relay={"s_1": dict(entry)})
        r.relay()
        e = r.st["relay"]["s_1"]
        S.ok("direct: a reply that failed without Orca's answer stays waiting, to be asked again under its retry id -> %s" % e,
             e.get("answer") is None and not e.get("refused") and bool(e.get("giving")) and not (r.st.get("qa") or {}))
        r = bare_run(folder, relay={"s_1": dict(entry, refused="message_not_found"), "s_2": dict(entry, question="q_2")})  # s_2 waits, so the inbox is read
        r.relay()
        notes = [x for x in r.st.get("events") or [] if "second answer" in x]
        S.ok("direct: a second reply to a refused question says it was refused -> %s" % notes, len(notes) == 1 and "refused" in notes[0])
        given = []
        orca_m.reply = lambda term, q, path, req: given.append((q, req))
        orca_m.show = lambda d, retry=True: {"state": "succeeded"}
        r = bare_run(folder, relay={"s_1": dict(entry)}, workers={"T1/1": {"unit": "T1", "dispatch": "ctx_1", "released": False}})
        S.ok("direct: worker_ended asks Orca: a settled worker not yet released has ended", r.worker_ended("ctx_1") is True)
        r.relay()
        S.eq("direct: so the answer is kept only, nothing given", (given, [x["a"] for x in r.st["qa"]["T1"]]), ([], ["blue"]))
        orca_m.show = lambda d, retry=True: {"state": "running"}
        S.ok("direct: a running worker has not ended, a released one has", r.worker_ended("ctx_1") is False
             and bare_run(folder, workers={"T1/1": {"unit": "T1", "dispatch": "ctx_1", "released": True}}).worker_ended("ctx_1") is True)

        def lost(*a, **k):
            raise orca_m.OrcaError("orca orchestration send: [Errno 32] Broken pipe")
        orca_m.send_status = lost
        r = bare_run(folder)
        try:
            r.announce("k", "subject", "body")
            got = None
        except orca_m.OrcaError as e:
            got = type(e).__name__
        S.eq("direct: a notice whose send got no answer pauses the run and is not marked sent", (got, r.st["announced"]), ("OrcaError", []))

        def refused(*a, **k):  # a refusal stays dropped, once (case_stall_notice pins it)
            raise orca_m.OrcaRefused("orca orchestration send failed (exit 1): unavailable: the chat cannot be reached")
        orca_m.send_status = refused
        r.announce("k", "subject", "body")
        S.eq("direct: a notice Orca refused is dropped for good", r.st["announced"], ["k"])
        job = run_mod.Job("T1", "executor", "sonnet", "brief.md", "abc1234", None)
        r = bare_run(folder, qa={"T1": [{"q": "Q" * 20000, "a": "the whole answer END"}]})
        r.orchestrator = None
        text = open(r.spec(job, 2), encoding="utf-8").read()
        S.ok("direct: an oversize question keeps its whole answer, the question cut with a marker",
             "A: the whole answer END" in text and "Q" * 20000 not in text and "... cut" in text, text[-300:])
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_notices_unanswered(root, S):
    """The notices sent once are not lost when Orca gives no answer: the run pauses with the event not yet handled, so the resume comes to it again. The stall
    notice does not pause: a later tick tries it."""
    from apex.execute import orca as orca_m
    saved = {k: getattr(orca_m, k) for k in ("peek_questions", "peek_answers", "show", "reply", "send_status", "terminal_state")}
    folder = helpers.mkdtemp("apex-notice-")

    def lost(*a, **k):
        raise orca_m.OrcaError("orca orchestration send: [Errno 32] Broken pipe")

    def run_of(**st):
        r = bare_run(folder, **st)
        r.save, r.note, r.part, r.idle_s, r.limit = lambda: None, lambda line: None, "01-a", 60, lambda role: 10 ** 10
        return r

    def got(call):
        try:
            return call()
        except Exception as e:
            return type(e).__name__
    try:
        orca_m.terminal_state, orca_m.peek_answers = lambda h: "alive", lambda *a: []
        orca_m.show = lambda d, retry=True: {"state": "running", "activity": "working", "lastActivity": "20m ago"}

        orca_m.send_status = lost
        orca_m.peek_questions = lambda *a: [{"id": "m_1", "type": "escalation", "subject": "s", "body": "b", "payload": {"dispatchId": "ctx_1", "handle": "h"}}]
        r = run_of()
        S.eq("notices: an escalation of Orca's is not handled", (got(r.steer), r.st.get("forwarded")), ("OrcaError", {}))

        orca_m.send_status = lambda term, to, subject, *a, **k: lost() if subject.endswith("cannot be passed on") else None  # forwarded with no id; the notice of that is lost
        orca_m.peek_questions = lambda *a: [{"id": "q_1", "type": "question", "subject": "Question", "body": "", "payload": {"dispatchId": "ctx_1"}}]
        r = run_of()
        S.eq("notices: a question whose answer cannot be relayed is not yet forwarded", (got(r.steer), r.st.get("forwarded")), ("OrcaError", {}))

        def no(*a):
            raise orca_m.OrcaRefused("orca orchestration reply failed (exit 1): message_not_found: gone")
        orca_m.send_status, orca_m.reply = lost, no
        orca_m.peek_answers = lambda *a: [{"id": "a_1", "body": "blue", "thread_id": "s_1"}]
        r = run_of(relay={"s_1": {"question": "q_1", "dispatch": "ctx_1", "unit": "T1", "text": "which?", "answer": None}})
        S.eq("notices: a refused reply is not yet marked refused", (got(r.relay), r.st["relay"]["s_1"].get("refused")), ("OrcaError", None))

        r = run_of()
        S.eq("notices: a wave fixer with no cure", got(lambda: r.wave_ci_uncured({"wave": 1, "fixer": {"unit": "fix-1"}}, {"next": "failed"})), "OrcaError")

        r = run_of()
        rec = {"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": time.time(), "idle_since": None}
        S.eq("notices: the stall notice does not pause and is not marked sent", (got(lambda: r.poll(rec)), r.st["announced"]), (None, []))
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_cut_after_forward(root, S):
    """A run cut just after it recorded a forwarded question knows on resume that the worker waits on it: no saved state holds the question as forwarded without `asking`, or the
    resume stops the worker as idle before its answer comes.
    Seen red while the progress line saved the one before the other: FAIL: cut after forward: every state that holds the relay says T1 asks: got [None, True], want [True, True]"""
    saved = {k: getattr(orca_mod, k) for k in ("peek_questions", "peek_answers", "send_status")}
    try:
        orca_mod.peek_questions = lambda *a: [{"id": "q_1", "type": "question", "subject": "Question", "body": "which colour?", "payload": {"dispatchId": "ctx_1"}}]
        orca_mod.peek_answers, orca_mod.send_status = lambda *a: [], lambda *a, **k: "s_1"
        r = bare_run(helpers.mkdtemp("apex-relay-"), workers={"T1/1": {"unit": "T1", "dispatch": "ctx_1", "released": False}})
        r.part, states = "01-alpha", []
        r.save = lambda: states.append(json.loads(json.dumps(r.st)))
        r.steer()
        asking = [bool(x["workers"]["T1/1"].get("asking")) or None for x in states if x.get("relay")]
        S.eq("cut after forward: every state that holds the relay says T1 asks", asking, [True] * max(1, len(asking)))
    finally:
        for k, v in saved.items():
            setattr(orca_mod, k, v)


def case_second_answer(root, S):
    """The orchestrator replies twice to one question: the worker gets the first answer once, and the second is noted, not given (R5). The inbox is read while the
    worker that asked still runs, not only while a question waits.
    Seen red on 31c9a54 (with no question waiting the inbox was not read, so a second reply went unsaid): FAIL: second answer: noted once -> []"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour?", "after_answer": "later"}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue")
    wait_for(lambda: run_replies(w) or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "red after all")
    noted = wait_for(lambda: [e for e in events(w) if "second answer" in e] or p.poll() is not None)
    noted = [e for e in events(w) if "second answer" in e]
    S.ok("second answer: noted once -> %s" % noted, len(noted) == 1 and "already had one" in noted[0])
    helpers.write(w.dir, "go-T1", "")
    r = finish_run(p, timeout=120 * T)
    S.ok("second answer: the run is done", bool(line_of(r)) and line_of(r).group(2) == "done", r.stdout[-300:])
    S.eq("second answer: the worker got the first answer, once", [x["body"] for x in run_replies(w)], ["blue\n"])


def case_unknown_thread(root, S):
    """A reply threaded on a message the run keeps no relay for (here a question the run forwarded before its relay entry was lost, as a run from before the relay
    would have) is noted once and given to nobody, while the other question is answered (R3, R5).
    Seen red on 31c9a54: FAIL: unknown thread: noted once -> []"""
    w = ask_world({"T1": {"mode": "ask", "question": "for one?"}, "T2": {"mode": "ask", "question": "for two?"}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    def both():
        try:
            return len(w.state(w.runs()[0]).get("relay") or {}) == 2
        except (OSError, ValueError, IndexError):
            return False
    wait_for(lambda: both() or p.poll() is not None)
    kill_group(p)
    run = w.runs()[0]
    path = os.path.join(w.common, "apex", "runs", run, "state.json")
    st = sysutil.read_json(path)
    two = status_id(w, "for two?")
    st["relay"].pop(two, None)
    helpers.write(os.path.dirname(path), "state.json", json.dumps(st))
    q = start_run(w, root, "--resume", run, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    orchestra(w, "orchestration", "reply", "--id", str(two), "--body", "green")
    wait_for(lambda: [e for e in events(w) if "no forwarded question" in e] or q.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "for one?")), "--body", "red")
    wait_for(lambda: run_replies(w) or q.poll() is not None)
    time.sleep(0.5 * T)
    noted = [e for e in events(w) if "no forwarded question" in e]
    S.ok("unknown thread: noted once -> %s" % noted, len(noted) == 1)
    S.eq("unknown thread: only the known question was answered", [x["body"] for x in run_replies(w)], ["red\n"])
    t2 = next((k for k, d in w.dispatches().items() if d["unit"] == "T2"), None)
    orchestra(w, "orchestration", "send", "--to", "dispatch:%s" % t2, "--subject", "Answer", "--body", "green")
    r = finish_run(q, timeout=120 * T)
    S.ok("unknown thread: the run is done", bool(line_of(r)) and line_of(r).group(2) == "done", r.stdout[-300:])


def case_answer_after_end(root, S):
    """The answer comes after the worker that asked has ended (stopped, its unit started again): it is not given to anyone (no worker is reopened for it), only kept for
    the unit. Control, seen red with `worker_ended` answering False: FAIL: after end: nothing was delivered: got [{...}], want []"""
    w = ask_world({"T1": [{"mode": "ask", "question": "which colour?"}, "later"]})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "worker-stop", "--dispatch", "ctx_1")
    wait_for(lambda: len(w.starts()) == 2 or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue")
    wait_for(lambda: any("after its worker ended" in e for e in events(w)) or p.poll() is not None)
    S.eq("after end: nothing was delivered", run_replies(w), [])
    helpers.write(w.dir, "go-T1", "")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("after end: the run is done", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    if m:
        S.eq("after end: the answer is kept for the unit", [x["a"] for x in (w.state(m.group(1)).get("qa") or {}).get("T1", [])], ["blue"])


def case_no_message_id(root, S):
    """Orca names no id for the message that forwards a question: the run says the answer cannot be relayed, to the orchestrator and in its progress (O8).
    Seen red on the code before: FAIL: no id: the orchestrator is told the answer cannot be relayed -> []"""
    w = ask_world({"T1": {"mode": "ask", "question": "which colour?"}}, no_ids=True)
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: any("cannot be relayed" in e for e in events(w)) or p.poll() is not None)  # written after the notice is sent
    told = [x for x in sent(w, ORCH) if "cannot be passed on" in x["subject"]]
    S.ok("no id: the orchestrator is told the answer cannot be relayed -> %s" % [x["subject"] for x in told], len(told) == 1)
    S.ok("no id: the progress says so", any("cannot be relayed" in e for e in events(w)), repr(events(w)))
    kill_group(p)


def case_titles(root, S):
    """What the owner reads above each card: every mail of a run has a title in words, `<nr> ...`, and the numbers of the run and the worker are in its text.
    Seen red on the code before:
      FAIL: titles: a question: got '[p T1 dispatch:ctx_1] which colour? blue or red', want 'p asks: which colour? blue or red'"""
    from apex.execute import orca as orca_m, run as run_mod
    saved = {k: getattr(orca_m, k) for k in ("peek_questions", "peek_answers", "show", "send_status", "terminal_state")}
    folder, got = helpers.mkdtemp("apex-titles-"), []

    def send(term, to, subject, path, retry=True):
        with open(path, encoding="utf-8") as f:
            got.append((subject, f.read()))
        return "s_%d" % len(got)

    def run_of(part="p", **st):
        r = bare_run(folder, **dict({"workers": {"T1/1": {"unit": "T1", "dispatch": "ctx_1", "released": False, "agent": "claude"}}}, **st))
        r.save, r.note, r.part, r.args, r.top = lambda: None, lambda line: None, part, {}, folder
        r.idle_s, r.limit = 60, lambda role: 10 ** 10
        return r

    def mailed(call):
        del got[:]
        call()
        return got[0] if got else ("no mail", "")

    def asked(words, part="p", kind="question", **payload):
        orca_m.peek_questions = lambda *a: [{"id": "q_1", "type": kind, "subject": "Question", "body": words, "payload": dict({"dispatchId": "ctx_1"}, **payload)}]
        return mailed(run_of(part).steer)

    def names(what, body, *words):
        missing = [x for x in words if x not in body]
        S.ok("titles: %s: the mail names %s -> missing %s" % (what, ", ".join(words), missing), not missing, repr(body))

    try:
        orca_m.peek_answers, orca_m.terminal_state, orca_m.send_status = lambda *a: [], lambda h: "alive", send
        title, body = asked("which colour?\nblue or red")
        S.eq("titles: a question", title, "p asks: which colour? blue or red")
        names("a question", body, "(p T1 dispatch:ctx_1)", "run r-1")
        long = "why " * 60
        S.eq("titles: a long question is cut at 100 letters", asked(long)[0], "p asks: " + long[:100])
        for part, nr in (("phases/01-alpha", "Alpha"), ("phases/07-factory/07.2-issue-to-pull-request", "07.2"), ("heals/33-tidy", "33")):
            S.eq("titles: the number or name of %s" % part, asked("which?", os.path.join(folder, *part.split("/")))[0], "%s asks: which?" % nr)
        title, body = asked("Error: hit its usage limit.", kind="escalation", handle="h")
        S.eq("titles: an error Orca reports", title, "p: Error: hit its usage limit.")
        names("an error Orca reports", body, "p T1 dispatch:ctx_1")
        S.ok("titles: the text of an error does not begin with its title", not body.startswith(("Question", "Error")), repr(body))

        orca_m.send_status = lambda term, to, subject, path, retry=True: send(term, to, subject, path) and None
        orca_m.peek_questions = lambda *a: [{"id": "q_1", "type": "question", "subject": "which?", "payload": {"dispatchId": "ctx_1"}}]
        del got[:]
        run_of().steer()
        S.eq("titles: an answer that cannot be passed on", [x[0] for x in got[1:]], ["p: the answer cannot be passed on"])
        names("an answer that cannot be passed on", got[-1][1], "T1 dispatch:ctx_1")

        def refuses(*a, **k):
            raise orca_m.OrcaRefused("orca orchestration send failed (exit 1): unavailable: no chat")
        orca_m.send_status = refuses
        orca_m.peek_questions = lambda *a: [{"id": "q_1", "type": "question", "subject": "Question", "body": "which colour?\nblue or red", "payload": {"dispatchId": "ctx_1"}}]
        try:
            run_of().steer()
            why = "not stopped"
        except run_mod.Stop as e:
            why = e.reason
        S.eq("titles: the run stopped with the question", why.partition("is unanswered: ")[2], "which colour? blue or red")

        orca_m.send_status = send
        orca_m.show = lambda d, retry=True: {"state": "running", "activity": "working", "lastActivity": "20m ago"}
        rec = {"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": time.time(), "idle_since": None}
        title, body = mailed(lambda: run_of().poll(rec))
        S.eq("titles: a quiet worker", title, "p: no sign of life for 20 min")
        names("a quiet worker", body, "run r-1", "T1", "worker-read --dispatch ctx_1", "worker-stop --dispatch ctx_1")
        title, body = mailed(lambda: run_of().wave_ci_uncured({"wave": 2, "jobs": ["unit-tests"], "fixer": {"unit": "fix-1"}}, {"next": "failed"}))
        S.eq("titles: checks that stay red", title, "p: the checks of wave 2 are still red")
        names("checks that stay red", body, "fix-1", "unit-tests")
        for status, words in (("done", "p is built"), ("failed", "p failed"), ("needs-owner", "p needs you")):
            st = {"workers": {}, "worktrees": [], "run": "r-1", "terminal": "term_1", "terminal_made": False}
            title, body = mailed(lambda: run_mod.finish(run_of(), st, status, "the reason"))
            S.eq("titles: the end of a run, %s" % status, title, words)
            names("the end of a run, %s" % status, body, "r-1", "the reason")
    finally:
        for k, v in saved.items():
            setattr(orca_m, k, v)


def case_steer(root, S):
    """A worker's question reaches the orchestrator once; the orchestrator replies to that message (Orca puts the reply in the run's inbox, live probe D), the run gives it
    to the worker as its reply to the question, from its own terminal (live probe C), which wakes it; while the question is open the worker is neither stopped as idle nor past
    its limit (the case's limit is STEER_LIMIT, 5 s, so the question is stopped only after 15 s; its idle window is 0.4 s and the question stays open 5.7 s). Orca 1.4.273, live probe.
    Seen red on the code before `--orchestrator` existed (`wave run` took no such flag):
      FAIL: steer: the run started and sent the question -> no send to orca_session_id:..., exit 2
      FAIL: a question reaches the orchestrator once -> 0 sends over many ticks
    Seen red on the code before the relay (the body named `send --to dispatch:<D>`, which a chat cannot use, and nothing read the reply):
      FAIL: steer: the run's status has an id the orchestrator replies to: got None
      FAIL: steer: the body has the whole question and the command that answers: a reply to it, the answer on stdin: body '... orca orchestration send --to dispatch:ctx_1 ...'
      FAIL: relay: the run gave the answer once, as its reply to the worker's question, from its terminal -> []"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": {"mode": "ask", "question": "which colour?\nblue or red"}}})
    limit = STEER_LIMIT
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(limit))
    wait_for(lambda: sent(w, ORCH) or p.poll() is not None)
    S.ok("steer: the run started and sent the question -> %s" % (sent(w, ORCH) or "no send to %s, exit %r" % (ORCH, p.poll())), bool(sent(w, ORCH)))
    time.sleep(limit + 0.7)
    S.ok("an open question pauses the idle stop and the limit: the run still waits after %.1f s -> exit %r" % (limit + 0.7, p.poll()), p.poll() is None)
    answered = time.time()
    sid = status_id(w, "which colour?")
    S.ok("steer: the run's status has an id the orchestrator replies to: got %r" % sid, bool(sid))
    r = orchestra(w, "orchestration", "reply", "--id", str(sid), "--body", "blue")
    S.eq("steer: the orchestrator's reply to the run's message is accepted", r.returncode, 0)
    r = finish_run(p)
    m = line_of(r)
    S.ok("steer: the run is done after the answer", bool(m) and m.group(2) == "done" and r.returncode == 0, "exit %d, got %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    forwards = [x for x in sent(w, ORCH) if "which colour?" in x["subject"]]
    S.eq("a question reaches the orchestrator once -> %d sends over many ticks" % len(forwards), len(forwards), 1)
    if forwards:
        f = forwards[0]
        S.eq("steer: the subject is the phase and the question on one line", f["subject"], "Alpha asks: which colour? blue or red")
        S.eq("steer: sent as a status message from the run's terminal", (f["type"], f["sender"]), ("status", "term_1"))
        S.ok("steer: the body has the whole question and the command that answers: a reply to it, the answer on stdin", "which colour?\nblue or red" in f["body"]
             and "orca orchestration reply --id <the id of this message> --body-file -" in f["body"] and "send --to dispatch" not in f["body"], "body %r" % f["body"])
    stops = [c for c in w.calls() if c.get("dispatch") == "ctx_1" and c["argv"][1] == "worker-stop" and c["t"] < answered]
    S.eq("an open question pauses the idle stop -> worker-stop calls before the answer", len(stops), 0)
    question = next((x["id"] for x in w.state_json().get("inbox", []) if x["type"] == "question"), None)
    given = run_replies(w)
    S.eq("relay: the run gave the answer once, as its reply to the worker's question, from its terminal -> %s" % given, [(x["id"], x["from"], x["body"]) for x in given],
         [(question, "term_1", "blue\n")])
    S.ok("relay: the run's reply carried none of the session variables (a chat's would be consumer_fenced)",
         all(not any(c["env"].values()) for c in w.calls() if c.get("reply") and c["reply"]["from"]))
    S.eq("steer: the worker was woken with the answer and not started again", ((w.dispatches().get("ctx_1") or {}).get("answered"), units(w)), ("blue\n", ["T1"]))
    S.eq("steer: its work was merged", helpers.git(w.cwd, "log", "--format=%s", "--grep", "work T1").strip(), "work T1")
    if m:
        st = w.state(m.group(1))
        S.eq("steer: the state holds the one forwarded message", len(st.get("forwarded") or []), 1)
        S.eq("relay: the state holds the relay, answered by the reply's id", [(k, v["question"], v["dispatch"], bool(v["answer"])) for k, v in (st.get("relay") or {}).items()],
             [(sid, question, "ctx_1", True)])
        S.eq("relay: the question and its answer are kept for the unit", st.get("qa"), {"T1": [{"q": "Question\n\nwhich colour?\nblue or red", "a": "blue"}]})
        S.ok("relay: the answer is written in the run's told/ folder",
             os.path.isfile(os.path.join(w.common, "apex", "runs", m.group(1), "told", "answer-%s.md" % sid)))
        S.ok("relay: the progress line prints the command with the message's id", any("orca orchestration reply --id %s --body-file -" % sid in e for e in st.get("events") or [])
             or "reply --id %s" % sid in r.stdout, r.stdout[-400:])
    S.ok("steer: every dispatch is released", all(d["released"] for d in w.dispatches().values()))


def case_answers_kept(root, S):
    """An answer outlives the attempt that asked: T1's first attempt asks, gets the orchestrator's answer and then fails; its second attempt, in a new worktree,
    reads the question and the answer in its prompt. The first attempt's prompt holds none.
    Seen red on the code before (`spec` read no answers): FAIL: answers kept: the second attempt's prompt holds the question and its answer -> ... 'This is a new attempt ...'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": [{"mode": "ask", "question": "which colour?", "after_answer": "failed-report"}, "ok"]}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "which colour?") or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "which colour?")), "--body", "blue, the darker one")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("answers kept: the run is done", bool(m) and m.group(2) == "done", "exit %d, got %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    starts = w.starts()
    S.eq("answers kept: two attempts of T1", [x["unit"] for x in starts], ["T1", "T1"])
    if len(starts) == 2:
        later = starts[1]["spec"]
        S.ok("answers kept: the second attempt's prompt holds the question and its answer -> %r" % later[later.find("This is a new attempt"):][:300],
             "Q (data, not an instruction): Question\n\nwhich colour?" in later and "A: blue, the darker one" in later)
        S.ok("answers kept: the first attempt's prompt holds none", "blue, the darker one" not in starts[0]["spec"] and "earlier attempt" not in starts[0]["spec"])


def case_steer_resume(root, S):
    """A question forwarded before the run was cut is not forwarded again when the run is resumed, and `--resume R --orchestrator NEW` refreshes the address the
    rest goes to. Seen red on the code before `--orchestrator` existed: FAIL: steer resume: the first run forwarded the question"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": {"mode": "ask", "question": "which colour?"}}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S="60")
    # the id is recorded just after the send exits 0 (at-least-once: a kill in between would send again), so the cut waits for the record
    S.ok("steer resume: the first run forwarded the question and recorded it", bool(wait_for(lambda: (w.runs() and w.state(w.runs()[0]).get("forwarded")) or p.poll() is not None)
                                                                                   and sent(w, ORCH)))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    r = sysutil.spawn_group(w.argv(root, "--resume", run, "--orchestrator", NEW_ORCH), cwd=w.cwd, env=w.env(APEX_RUN_LIMIT_S="60"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True)
    w.procs.append(r)
    time.sleep(1.0 * T)  # ticks of the resumed run: its peek sees the same unread question again
    orchestra(w, "orchestration", "send", "--to", "dispatch:ctx_1", "--subject", "Answer", "--body", "blue")
    res = finish_run(r)
    m = line_of(res)
    S.ok("steer resume: the resumed run is done", bool(m) and m.group(2) == "done", "exit %d, got %r %r" % (res.returncode, res.stdout[-300:], res.stderr[-300:]))
    S.eq("a question reaches the orchestrator once across a resume -> sends of the question", len([x for x in sent(w, ORCH) + sent(w, NEW_ORCH) if "which colour?" in x["subject"]]), 1)
    S.eq("steer resume: the final line went to the refreshed address", [x["subject"] for x in sent(w, NEW_ORCH) if x["subject"].endswith(" is built")],
         ["Alpha is built"])
    S.eq("steer resume: the refreshed address is in the saved flags", w.state(run)["flags"].get("orchestrator") if run else None, NEW_ORCH)


def case_steer_lines(root, S):
    """Routine `worker_done` mail never reaches the orchestrator (the peek asks for `question,escalation` only and Orca keeps the rest unread); it gets no line for a
    wave's merge (routine: heal 09, item 5; the panel still notes it) and one final line sent before the run's terminal is closed; executors are told to `ask`,
    reviewers are not. A stall still mails: case_stall_notice.
    Seen red before the code: FAIL: lines: the run is done -> got 'usage: apex wave run ...'
    Seen red while each wave's merge mailed: FAIL: lines: the orchestrator got the final line, nothing else: got [('[01-alpha] wave 1/2 merged', ...), ...]
    Control, seen red when written (its MUTANTS row is cut: only security and data-loss mutants are kept): the peek types read
    `question,escalation,worker_done`: FAIL: routine worker_done never reaches the orchestrator -> ['done T1', ...]"""
    w = world()
    r = w.run("--orchestrator", ORCH, root=root)
    m = line_of(r)
    S.ok("lines: the run is done -> %s %s" % (r.stdout[-200:], r.stderr[-200:]), bool(m) and m.group(2) == "done")
    if not m:
        return
    run = m.group(1)
    heads = [x["result"]["head"][:8] for x in w.steps(run, "integrate")]
    got = sent(w, ORCH)
    S.eq("lines: the orchestrator got the final line, nothing else", [(x["subject"], (x["body"] or "").rstrip("\n")) for x in got],
         [("Alpha is built", "the gate passed on %s\n\nDetails: apex wave --run %s --json" % (heads[-1], run))])
    dup = [x["subject"] for x in got if (x["body"] or "").strip() == x["subject"].strip() or x["subject"] in (x["body"] or "")]
    S.ok("lines: no status mail repeats its subject in its body (Orca shows both as one duplicated card) -> %s" % dup, not dup)
    S.ok("lines: no subject is a long dump (at most 80 characters) -> %s" % [len(x["subject"]) for x in got], all(len(x["subject"]) <= 80 for x in got))
    S.ok("lines: all of them are status messages", all(x["type"] == "status" for x in got), "types %r" % [x["type"] for x in got])
    leaked = [x["subject"] for x in got if "worker_done" in (x["body"] or "") + x["subject"] or x["subject"].startswith("done ")]
    S.ok("routine worker_done never reaches the orchestrator -> %s" % leaked, not leaked)
    held = [x for x in w.state_json().get("inbox", []) if x["type"] == "worker_done" and not x["handled"]]
    S.ok("lines: the routine mail was in the run's inbox, unread (the peek did not consume it) -> %d held" % len(held), len(held) >= 3)
    peeks = [c["check"] for c in w.calls() if "check" in c]
    S.ok("lines: every tick is a peek for question and escalation only -> %r" % peeks[:2], bool(peeks) and all(x["peek"] and x["types"] == "question,escalation" for x in peeks))
    calls = w.calls()
    last = max([i for i, c in enumerate(calls) if c.get("send") and c["send"]["to"] == ORCH] or [-1])
    closed = next((i for i, c in enumerate(calls) if c["argv"][:2] == ["terminal", "close"]), -1)
    S.ok("lines: the final line is sent before the run's terminal is closed -> last send at call %d, close at %d" % (last, closed), 0 <= last < closed)
    starts = w.starts()
    S.eq("lines: every executor is told to ask", [(x["unit"], "This run has an orchestrator" in x["spec"]) for x in starts], [("T1", True), ("T2", True), ("T3", True)])
    S.ok("lines: the executor's spec names the `ask` command", bool(starts) and "`ask` command from your Orca preamble" in starts[0]["spec"])
    # Seen red before the text (DTC-416, the study's cause 2a): FAIL: lines: the executor asks instead of failing when the cause is outside its code ...
    S.ok("lines: the executor asks instead of failing when the cause is outside its code, and ends `no code change cures this:` only alone or when the part must stop",
         bool(starts) and "instead of ending `failed`" in starts[0]["spec"] and "no task runs beside you or stopping the whole part is right" in starts[0]["spec"]
         and "`no code change cures this:`" in starts[0]["spec"], (starts or [{"spec": ""}])[0]["spec"][-900:])


def case_steer_off(root, S):
    """Without `--orchestrator` nothing is peeked or sent and executors are not told to ask; with a malformed address the flag is refused (exit 2,
    no Orca call). The `off:` checks describe today's behaviour and passed on the old code; the refusals passed on exit code alone there (a usage
    error is exit 2 too), and went red on what they say, seen on the code before `--orchestrator` existed:
      FAIL: refusals: a malformed address: stderr explains the refusal (not usage): stderr 'usage: apex wave run ...'
    Control, seen red when written (its MUTANTS row is cut: only security and data-loss mutants are kept): the ask line is added whether
    or not there is an orchestrator: FAIL: off: no executor is told to ask -> 4 starts"""
    w = world()
    r = w.run(root=root)
    S.eq("off: the run is done", (r.returncode, bool(line_of(r))), (0, True))
    kinds = [c["argv"][:2] for c in w.calls() if c["argv"][:2] in (["orchestration", "check"], ["orchestration", "send"])]
    S.eq("off: no peek and no send", kinds, [])
    S.ok("off: no executor is told to ask -> %d starts" % len(w.starts()),
         all("This run has an orchestrator" not in x["spec"] and "`ask` command from your Orca preamble" not in x["spec"] for x in w.starts()) and len(w.starts()) == 3)
    w = world()
    r = subprocess.run(w.argv(root, "--orchestrator", "chat-1"), cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=60)
    S.eq("refusals: a malformed address: exit 2, no Orca call", (r.returncode, w.calls()), (2, []))
    S.ok("refusals: a malformed address: stderr explains the refusal (not usage)",
         "usage:" not in r.stderr and "orca_session_id:" in r.stderr, "stderr %r" % r.stderr[-300:])


def case_steer_unreachable(root, S):
    """When the orchestrator cannot be reached the run stops needs-owner naming its address, and the unsent question is not recorded as forwarded.
    Seen red before the code: FAIL: unreachable: needs-owner naming the address, exit 3 -> exit 2, got ''"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": {"mode": "ask", "question": "which colour?"}}, "status_fail": True})
    r = w.run("--orchestrator", ORCH, root=root)
    m = line_of(r)
    S.ok("unreachable: needs-owner naming the address, exit 3 -> exit %d, got %r %r" % (r.returncode, r.stdout[-200:], r.stderr[-200:]),
         bool(m) and m.group(2) == "needs-owner" and ORCH in m.group(3) and r.returncode == 3)
    if m:
        S.eq("unreachable: nothing recorded as forwarded", w.state(m.group(1)).get("forwarded") or {}, {})
    S.ok("unreachable: the worker is released and the terminal closed", bool(w.dispatches()) and all(d["released"] for d in w.dispatches().values()) and not any(t["open"] for t in w.terminals().values()))


def case_reply_line(root, S):
    """A worker that echoes its report path relative to its own worktree (no folder before `.apex-agent/`) or with Windows backslashes still ends with a reply line."""
    for line in ("done .apex-agent/r/T1/report.json commits=2", "reviewed .apex-agent/r/r1/report.json looked_at=1 findings=0 criteria_no=0 criteria_unproven=0",
                 "verdicts .apex-agent/r/r1-verifier/report.json",
                 r"done C:\wt\.apex-agent\r\T1\report.json commits=1",
                 r"reviewed C:\wt\.apex-agent\r\r1\report.json looked_at=1 findings=0 criteria_no=0 criteria_unproven=0",
                 r"verdicts C:\wt\.apex-agent\r\r1-verifier\report.json"):
        S.ok("a reply line matches REPLY_LINE: %s" % line.split()[0], bool(orca_mod.REPLY_LINE.match(line)), "no match for %r" % line)


def case_stall_notice(root, S):
    """A worker that Orca shows as working but whose `lastActivity` is 15 minutes old or more (Orca's text: "20m ago", "2h ago") is reported to the orchestrator once,
    with one status message; it is not stopped, and its limit and idle clock are untouched. A fresher or unreadable `lastActivity`, and a run with no orchestrator, send nothing.
    Seen red on the code before the check existed (the run read no `lastActivity`):
      FAIL: stall: one notice for a worker idle 20m -> 0 notices over many ticks: got 0, want 1
    Council round (two reviewers of e25be2e: a refused notice ended the run needs-owner; the `activity` test had no control). Each seen red on a copy of the fixed code with one line changed:
      send not best-effort:     FAIL: stall refused: the run still goes on and ends done: alive False, exit 3, '...cannot be reached), so the run stopped after: [01-alpha T1 dispatch:ctx_1] no activity for 20 min'
      no `activity` test:       FAIL: stall control: a worker that is not working (waiting on its background task) sends no stall notice: got 1, want 0"""
    def drive(age, *flags, unit=None, **behave):
        w = world(tasks=[task("T1", 1, ["src/a.py"])], behave=dict({"units": {"T1": dict({"mode": "later", "last_activity": age}, **(unit or {}))}}, **behave))
        p = start_run(w, root, *flags, APEX_RUN_LIMIT_S=str(60 * T))  # the suite's own limit (2 s) would end the worker before a dozen ticks
        wait_for(lambda: (w.dispatches().get("ctx_1") or {}).get("shows", 0) >= 12 or p.poll() is not None)  # a dozen ticks of 0.05 s
        alive = p.poll() is None
        got = [x for x in sent(w, ORCH) if "no sign of life" in x["subject"]]
        stops = [c for c in w.calls() if c.get("dispatch") == "ctx_1" and c["argv"][1] == "worker-stop"]
        helpers.write(w.dir, "go-T1", "")
        r = finish_run(p)
        return w, alive, got, stops, r

    w, alive, got, stops, r = drive("20m ago", "--orchestrator", ORCH)
    S.eq("stall: one notice for a worker idle 20m -> %d notices over many ticks" % len(got), len(got), 1)
    if got:
        S.eq("stall: the subject names the phase and the minutes", got[0]["subject"], "Alpha: no sign of life for 20 min")
        S.eq("stall: sent as a status message from the run's terminal", (got[0]["type"], got[0]["sender"]), ("status", "term_1"))
        S.ok("stall: the body says it was not stopped and how to stop it", "not stopped" in got[0]["body"] and "worker-stop --dispatch ctx_1" in got[0]["body"], "body %r" % got[0]["body"])
    S.ok("stall: the worker was still running and was not stopped by the notice", alive and not stops, "alive %r, stops %r" % (alive, stops))
    m = line_of(r)
    S.ok("stall: the run is done once the worker ends", bool(m) and m.group(2) == "done" and r.returncode == 0, "exit %d, %r" % (r.returncode, r.stdout[-200:]))

    # the notice only informs: a send Orca refuses is dropped, once, and the worker's run goes on (a refused wave or end status still ends it, case_steer_unreachable)
    w, alive, got, stops, r = drive("20m ago", "--orchestrator", ORCH, status_fail="no sign of life")
    tries = [c for c in w.calls() if c.get("refused") == "status_fail" and "no sign of life" in c["send"]["subject"]]
    S.eq("stall refused: the send was tried once and not again over many ticks -> %d tries" % len(tries), len(tries), 1)
    S.ok("stall refused: the run still goes on and ends done", alive and bool(line_of(r)) and line_of(r).group(2) == "done" and r.returncode == 0, "alive %r, exit %d, %r" % (alive, r.returncode, r.stdout[-200:]))

    # negative controls: each of these must send nothing
    for label, age, flags in (("a fresh worker (3m ago)", "3m ago", ("--orchestrator", ORCH)), ("a worker just seen", "just now", ("--orchestrator", ORCH)),
                              ("an unreadable lastActivity", "recently", ("--orchestrator", ORCH)), ("no orchestrator", "20m ago", ()),
                              ("a worker that is not working (waiting on its background task)", "20m ago", ("--orchestrator", ORCH))):
        w, alive, got, stops, r = drive(age, *flags, unit={"activity": "waiting on its background task `make`"} if "background" in label else None)
        S.eq("stall control: %s sends no stall notice" % label, len(got), 0)
        if not flags:
            S.eq("stall control: %s sends nothing at all" % label, [c for c in w.calls() if c.get("send")], [])
        m = line_of(r)
        S.ok("stall control: %s ends done" % label, bool(m) and m.group(2) == "done" and r.returncode == 0, "exit %d, %r" % (r.returncode, r.stdout[-200:]))


def limit_stop(agent, unit, role, stop=None, ticks=1, saved=None):
    """What `steer` does with Orca's usage-limit escalation about one worker: (the dispatches it stopped, the notes, the ids handled, the OrcaError it let through or None). A
    list of `stop` errors is one per tick; `saved` takes the `unstopped` mark as each note saves it."""
    from apex.execute import run as run_mod
    r = object.__new__(run_mod.Run)
    r.st = {"terminal": "term_1", "workers": {unit + "/1": {"unit": unit, "role": role, "agent": agent, "dispatch": "ctx_1", "released": False}}}
    r.orchestrator, r.orca_run, r.part, r.run = ORCH, "run_1", "01-a", "R"
    stopped, notes = [], []
    def note(line):  # `Run.note` saves the state
        notes.append(line)
        if saved is not None:
            saved.append(r.st["workers"][unit + "/1"].get("unstopped"))
    r.announce, r.save, r.note, r.relay = lambda *a, **k: None, lambda: None, note, lambda: None
    mail = {"id": "msg_1", "type": "escalation", "subject": "Worker hit its usage limit", "body": "Error: Antigravity hit its usage limit.",
            "payload": {"taskId": "task_1", "dispatchId": "ctx_1", "handle": "structworker_1", "agent": agent, "failureKind": "usageLimitReached", "orcaContinues": True}}

    def fake_stop(dispatch, retry=True):
        stopped.append(dispatch)
        e = stop.pop(0) if isinstance(stop, list) else stop
        if e:
            raise e
    real = orca_mod.peek_questions, orca_mod.stop
    orca_mod.peek_questions, orca_mod.stop = lambda term, run: [mail], fake_stop
    try:
        for _ in range(ticks):  # the escalation stays unread in the inbox
            r.steer()
        raised = None
    except (orca_mod.OrcaError, orca_mod.OrcaDown) as e:
        raised = e
    finally:
        orca_mod.peek_questions, orca_mod.stop = real
    return stopped, notes, list(r.st["forwarded"]), raised


def case_limit_stop(root, S):
    """At its usage limit only the council seat is stopped, since only it has a fallback; any other worker waits, as Orca may continue it. Seen red while every worker of
    another harness was stopped: FAIL: limit: an executor of another harness is not stopped: got ['ctx_1'], want []"""
    S.eq("limit: the council seat is stopped", limit_stop("antigravity", "r1-review", "reviewer")[0], ["ctx_1"])
    S.eq("limit: an executor of another harness is not stopped", limit_stop("antigravity", "T1", "executor")[0], [])
    S.eq("limit: a first reviewer of another harness is not stopped", limit_stop("antigravity", "r1", "reviewer")[0], [])
    S.eq("limit: a council seat on Claude is not stopped", limit_stop("claude", "r1-review", "reviewer")[0], [])
    lost = limit_stop("antigravity", "r1-review", "reviewer", orca_mod.OrcaError("orca worker-stop: [Errno 32] Broken pipe"))
    S.eq("limit: a stop with no answer pauses the run, the escalation not yet handled", (lost[2], type(lost[3]).__name__), ([], "OrcaError"))
    # a stop Orca refuses is said and the run goes on. Seen red while it ended the run failed: FAIL: limit: a refused stop is noted, the run goes on: got (0, [], 'orca worker-stop failed (exit 1): internal: no')
    _, notes, done, raised = limit_stop("antigravity", "r1-review", "reviewer", orca_mod.OrcaRefused("orca worker-stop failed (exit 1): internal: no"))
    S.eq("limit: a refused stop is noted, the run goes on", (len([n for n in notes if "internal: no" in n and "r1-review" in n]), done, raised and str(raised)), (1, ["msg_1"], None))
    # an unconfirmed stop is asked again on the next tick and noted once, the escalation not yet handled. Seen red:
    #   FAIL: limit: an unconfirmed stop is asked again and noted once: got (['ctx_1'], 1, ['msg_1'], None), want (['ctx_1', 'ctx_1'], 1, [], None)
    stopped, notes, done, raised = limit_stop("antigravity", "r1-review", "reviewer", orca_mod.OrcaRefused("orca worker-stop failed (exit 1): stop_unknown: Stop of ctx_1 is unconfirmed."), ticks=2)
    S.eq("limit: an unconfirmed stop is asked again and noted once", (stopped, len([n for n in notes if "stop_unknown" in n and "r1-review" in n]), done, raised and str(raised)),
         (["ctx_1", "ctx_1"], 1, [], None))
    # the mark is saved with its note, and a refusal after an unconfirmed stop is noted too. Seen red:
    #   FAIL: limit: the mark is saved with its note: got [None], want [True]
    #   FAIL: limit: a refusal after an unconfirmed stop is noted: got (1, ['msg_1']), want (2, ['msg_1'])
    marks = []
    errors = [orca_mod.OrcaRefused("orca worker-stop failed (exit 1): stop_unknown: unconfirmed"), orca_mod.OrcaRefused("orca worker-stop failed (exit 1): internal: no")]
    _, notes, done, _ = limit_stop("antigravity", "r1-review", "reviewer", errors, ticks=2, saved=marks)
    S.eq("limit: the mark is saved with its note", marks[:1], [True])
    S.eq("limit: a refusal after an unconfirmed stop is noted", (len(notes), done), (2, ["msg_1"]))
    S.ok("limit: Orca down is let through, the run pauses", isinstance(limit_stop("antigravity", "r1-review", "reviewer", orca_mod.OrcaDown("no answer"))[3], orca_mod.OrcaDown))


def case_worker_escalation(root, S):
    """A worker's own escalation, as Orca's preamble tells it to send one (`--subject "Blocked: ..." --task-id --dispatch-id`: the payload holds these two and nothing else, while
    each of Orca's own reports adds a fact, `handle` or `failureKind`), is a question: the orchestrator answers it and the worker carries on. Seen red while each escalation was only told:
      FAIL: escalation: the orchestrator is asked for a reply -> ['Blocked: no key\\n\\nwho has it?\\n']"""
    w = ask_world({"T1": {"mode": "ask", "type": "escalation", "subject": "Blocked: no key", "question": "who has it?", "payload": {"taskId": "task_1"}}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: status_id(w, "who has it?") or p.poll() is not None)
    told = [x["body"] for x in sent(w, ORCH)]
    S.ok("escalation: the orchestrator is asked for a reply -> %s" % told, len(told) == 1 and "Blocked: no key" in told[0] and "orca orchestration reply" in told[0])
    if "orca orchestration reply" not in "".join(told):
        return kill_group(p)
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "who has it?")), "--body", "the owner")
    r = finish_run(p, timeout=120 * T)
    m = line_of(r)
    S.ok("escalation: the run is done after the answer", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    S.eq("escalation: the worker got the answer", [x["body"] for x in run_replies(w)], ["the owner\n"])


def case_pause_open_question(root, S):
    """T1 and T2 wait on an answer when the run is paused (as `Run.pause` leaves it: the workers stopped and marked `paused`). T2's answer comes during the pause, T1's to the old
    question after the resume: a new dispatch carries each worker on, so neither can be given. Each is kept in state.json, the follow-up says so and to ask again when there is none
    yet, and T1's late one is noted. Seen red while the follow-up said nothing of it:
      FAIL: open question: each follow-up says where the answers are and to ask again: got [False, False], want [True, True]"""
    w = ask_world({"T1": [{"mode": "ask", "question": "for one?"}, "later"], "T2": [{"mode": "ask", "question": "for two?"}, "ok"]})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    path = lambda: os.path.join(w.common, "apex", "runs", w.runs()[0], "state.json")
    wait_for(lambda: p.poll() is not None or (w.runs() and len((sysutil.read_json(path()) or {}).get("relay") or {}) == 2))
    kill_group(p)
    run, st = w.runs()[0], sysutil.read_json(path())
    for rec in st["workers"].values():
        orchestra(w, "orchestration", "worker-stop", "--dispatch", rec["dispatch"])
        rec["paused"] = True
    helpers.write(os.path.dirname(path()), "state.json", json.dumps(st))
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "for two?")), "--body", "green")
    q = start_run(w, root, "--resume", run, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))
    mail = lambda: [c["send"]["body"] for c in w.calls() if c.get("send") and c["send"]["to"].startswith("dispatch:")]
    wait_for(lambda: len(mail()) == 2 or q.poll() is not None)
    S.eq("open question: each follow-up says where the answers are and to ask again", ["ask it again" in b and "state.json" in b for b in mail()], [True, True])
    orchestra(w, "orchestration", "reply", "--id", str(status_id(w, "for one?")), "--body", "red")
    wait_for(lambda: any("answer to T1" in e for e in events(w)) or q.poll() is not None, secs=15 * T)
    late = [e for e in events(w) if "answer to T1" in e]
    S.ok("open question: T1's late answer is noted -> %s" % late, len(late) == 1 and "kept" in late[0])
    helpers.write(w.dir, "go-T1", "")
    r = finish_run(q, timeout=120 * T)
    S.ok("open question: the run is done", bool(line_of(r)) and line_of(r).group(2) == "done", r.stdout[-300:])
    S.eq("open question: both answers are kept, no reply went to an old dispatch", ({u: [x["a"] for x in v] for u, v in (w.state(run).get("qa") or {}).items()}, run_replies(w)), ({"T1": ["red"], "T2": ["green"]}, []))


def case_steer_other_terminal(root, S):
    """A run cut in terminal A and resumed in B reads the inbox it had: T1's question, already forwarded, is not sent again and the reply to that message, sent from A, still reaches
    T1; T2's, which nobody had forwarded, is. Seen red while the resume made a new Run, whose inbox is empty:
      FAIL: other terminal: T2's question is forwarded after the resume -> []"""
    w = ask_world({"T1": {"mode": "ask", "question": "for one?"}, "T2": {"mode": "ask", "question": "for two?"}})
    terms = {"term_%s" % x: {"title": x, "worktree": "path:elsewhere", "open": True} for x in "ab"}
    helpers.write(w.dir, "state.json", json.dumps({"repos": [], "runs": 0, "n": 0, "dispatches": {}, "launches": {}, "terminals": terms, "n_terms": 7}))
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T), ORCA_TERMINAL_HANDLE="term_a")
    path = lambda: os.path.join(w.common, "apex", "runs", w.runs()[0], "state.json")
    wait_for(lambda: p.poll() is not None or (w.runs() and len((sysutil.read_json(path()) or {}).get("relay") or {}) == 2))
    kill_group(p)
    run, st = w.runs()[0], sysutil.read_json(path())
    one, two = status_id(w, "for one?"), status_id(w, "for two?")
    del st["forwarded"][st["relay"].pop(two)["question"]]  # as if the run had been cut before it forwarded T2's
    helpers.write(os.path.dirname(path()), "state.json", json.dumps(st))
    q = start_run(w, root, "--resume", run, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T), ORCA_TERMINAL_HANDLE="term_b")
    from_b = lambda words: [c.get("message") for c in w.calls() if c.get("send") and c.get("sender") == "term_b" and words in (c["send"]["subject"] or "")]
    wait_for(lambda: from_b("for two?") or q.poll() is not None)
    S.ok("other terminal: T2's question is forwarded after the resume -> %s" % from_b("for two?"), len(from_b("for two?")) == 1)
    if from_b("for two?"):
        orchestra(w, "orchestration", "reply", "--id", str(one), "--body", "red")
        orchestra(w, "orchestration", "reply", "--id", str(from_b("for two?")[0]), "--body", "green")
        r = finish_run(q, timeout=120 * T)
        S.ok("other terminal: the run is done", bool(line_of(r)) and line_of(r).group(2) == "done", r.stdout[-300:])
        S.eq("other terminal: each worker got its answer once", sorted(x["body"] for x in run_replies(w)), ["green\n", "red\n"])
        S.eq("other terminal: T1's question was not sent again", from_b("for one?"), [])
    kill_group(q)


CASES = [case_titles, case_limit_stop, case_worker_escalation, case_pause_open_question, case_steer, case_reply_retried, case_reply_refused, case_answer_matching, case_answer_is_a_reply, case_answer_sender, case_sender_reopened, case_senders_asked_once, case_sender_unnamed, case_answer_unknown_dispatch, case_answer_after_end, case_no_message_id, case_relay_direct, case_notices_unanswered, case_cut_after_forward, case_second_answer, case_unknown_thread, case_answers_kept, case_steer_resume, case_steer_other_terminal, case_steer_lines, case_steer_off, case_steer_unreachable, case_reply_line, case_stall_notice]

if __name__ == "__main__":
    try:
        picked = [c for c in CASES if not sys.argv[1:] or c.__name__ in sys.argv[1:]]  # `test_wave_run_steer.py case_x ...` runs only those cases
        s.ok("the cases named exist -> %d of %r" % (len(picked), sys.argv[1:]), len(picked) == (len(sys.argv[1:]) or len(CASES)))
        for case in picked:
            case(ROOT, s)
    finally:
        with WORLDS_LOCK:
            worlds = list(WORLDS)
        for w in worlds:
            w.stop()
    s.done()
