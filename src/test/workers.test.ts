// The life of one worker, by the numbers of the table "Rules learnt about Orca and Windows" (research/ts-1), against the toy
// Orca. A rule without a case is a failure.
//
// Controls, each seen red with the rule broken in src/build/workers.ts:
//   a result taken that came after nobody coordinates: `worker that chose alone = done, want sent back`
//   a question handed on like a finished task: `reviewer with a question = failed, want asking`
//   the last line read at once: `reply line missing, want done`
//   a stop that leaves the unanswered follow-up: `live agents after the stop = 1, want 0`
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import type { WorkerRecord } from '../build/runfiles.ts';
import { workers, type Outcome, type Want, type Worker } from '../build/workers.ts';
import { HostError, type Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { ToyOrca } from './toys/orca.ts';

const OWED = [19, 20, 21, 23, 24, 25, 26, 27, 28, 29, 30, 32, 48];
const SENTENCE = /No one coordinates Run/;

const made: string[] = [];
after(() => made.forEach((path) => rmSync(path, { recursive: true, force: true })));

function temp(): string {
  const path = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-workers-')));
  made.push(path);
  return path;
}

/** A thread with its sender, its run folder and the records of its workers, which outlive a driver. */
async function world(permissions?: 'owner') {
  const orca = new ToyOrca();
  /** what `worker-show` says other than the toy does, by dispatch */
  const shows = new Map<string, object>();
  const run: ToyOrca['run'] = async (args, options) => {
    const out = await orca.run(args, options);
    const over = args[1] === 'worker-show' ? shows.get(args[args.indexOf('--dispatch') + 1]!) : undefined;
    if (!over || out.code !== 0) return out;
    const body = JSON.parse(out.stdout);
    return { ...out, stdout: JSON.stringify({ ...body, result: { ...body.result, ...over } }) };
  };
  const host = orcaHost({ run, now: orca.now, sleep: orca.sleep, home: '/toy/home', env: {} });
  const session = await host.open(undefined, 'a thread');
  const folder = temp();
  const records: Record<string, WorkerRecord> = {};
  /** a driver: each one is new and knows only what the records hold */
  const driver = (with_: Host = host) =>
    workers({
      host: with_, session: () => session, records, save: async () => {}, folder, run: 'r1', now: orca.now, sleep: orca.sleep,
      ...(permissions ? { permissions } : {}),
    });
  const want = (over: Partial<Want> = {}): Want => ({
    unit: 'T1', role: 'executor', attempt: 1, worktree: temp(), agent: 'claude', model: 'sonnet', title: 'T1', brief: '/toy/brief.md', ...over,
  });
  const record = (key: string) => records[key] as Worker;
  const dispatch = (key: string) => record(key).dispatch!;
  const report = (key: string) => join(record(key).worktree, '.apex-agent', 'r1', record(key).unit, 'report.json');
  const writes = (key: string, data: object) => {
    mkdirSync(dirname(report(key)), { recursive: true });
    writeFileSync(report(key), JSON.stringify(data));
  };
  const line = (key: string, word = 'done', rest = ' commits=1') => `${word} ${report(key)}${rest}`;
  const ends = (key: string, word = 'done', rest?: string) => {
    orca.says(dispatch(key), line(key, word, rest));
    orca.settles(dispatch(key));
  };
  const life = driver();
  const started = async (over?: Partial<Want>) => life.start(want(over));
  /** what the message of a send or a reply holds */
  const sent = (command: string) => {
    const args = orca.calls.filter((call) => call.args[1] === command).at(-1)!.args;
    return readFileSync(args[args.indexOf('--body-file') + 1]!, 'utf8');
  };
  return { orca, shows, host, session, folder, records, driver, life, want, started, record, dispatch, report, writes, line, ends, sent };
}

type World = Awaited<ReturnType<typeof world>>;
const later = (w: World, seconds: number) => (w.orca.time += seconds * 1000);
const is = (got: Outcome, want: Outcome['kind'], what: string) => assert.equal(got.kind, want, `${what} = ${got.kind}, want ${want}: ${JSON.stringify(got)}`);
const why = (got: Outcome, text: RegExp) => assert.match('why' in got ? got.why : JSON.stringify(got), text);

const CASES: [rules: number[], name: string, check: () => Promise<void>][] = [
  [[], 'a worker that finished is released once, its line is handed on whole and its report is kept', async () => {
    const w = await world();
    const key = await w.started({ role: 'reviewer' });
    is(await w.life.look(key), 'working', 'a worker at work');
    w.writes(key, { findings: [] });
    w.ends(key, 'reviewed', ' looked_at=1 findings=0 criteria_no=0 criteria_unproven=0');
    const got = await w.life.look(key);
    is(got, 'done', 'reviewer that ended');
    assert.equal(got.kind === 'done' && got.line, w.line(key, 'reviewed', ' looked_at=1 findings=0 criteria_no=0 criteria_unproven=0'));
    assert.ok(w.orca.workers[0]!.released);
    assert.deepEqual([w.record(key).released, w.record(key).state, w.record(key).report], [true, 'succeeded', join(w.folder, 'reports', 'T1', 'report.json')]);
    assert.deepEqual(JSON.parse(readFileSync(w.record(key).report!, 'utf8')), { findings: [] });
    is(await w.driver().look(key), 'done', 'the same worker after a cut');
    assert.equal(w.orca.count('orchestration worker-release'), 1);
  }],
  [[], 'the counts of a line are handed on also when the agent wrote on after it', async () => {
    const w = await world();
    const key = await w.started({ role: 'reviewer' });
    const line = w.line(key, 'reviewed', ' looked_at=1 findings=0');
    w.orca.says(w.dispatch(key), line, 'Now I close.');
    w.orca.settles(w.dispatch(key));
    const got = await w.life.look(key);
    assert.equal(got.kind === 'done' && got.line, line);
  }],
  // on macOS a folder under `/var` is told as one under `/private/var`. Seen red: `start through a link = cut, want T1/1`
  [[], 'an agent is found in its worktree also when the host names it through a link', async () => {
    const w = await world();
    const real = temp();
    const link = join(temp(), 'linked');
    symlinkSync(real, link, 'junction');
    const life = w.driver({
      ...w.host,
      start: async (...args) => {
        await w.host.start(...args);
        throw new HostError('unsure', 'cut');
      },
      agents: async (session) => (await w.host.agents(session)).map((agent) => ({ ...agent, workspace: link })),
    });
    const got = await life.start(w.want({ worktree: real })).catch((error: Error) => error.message);
    assert.equal(got, 'T1/1', `start through a link = ${got}, want T1/1`);
  }],
  [[24], 'the last line is waited for when the end comes before it', async () => {
    const w = await world();
    const key = await w.started();
    w.orca.settles(w.dispatch(key));
    const early = await w.life.look(key);
    later(w, 5);
    w.orca.says(w.dispatch(key), w.line(key));
    const got = await w.life.look(key);
    assert.equal(got.kind, 'done', `reply line missing, want done: ${JSON.stringify(got)}`);
    is(early, 'working', 'ended with no line yet');
  }],
  [[24], 'a last line that is still being written is not taken yet', async () => {
    const w = await world();
    const key = await w.started();
    const whole = w.line(key, 'done', ' commits=2');
    w.orca.says(w.dispatch(key), whole.slice(0, -' commits=2'.length));
    w.orca.settles(w.dispatch(key));
    let reads = 0;
    // the rest is written after the first look at the text
    const life = w.driver({ ...w.host, read: async (agent) => {
      const got = await w.host.read(agent);
      if (++reads === 1) w.orca.workers.at(-1)!.transcript.at(-1)!.blocks = [{ type: 'text', text: whole }];
      return got;
    } });
    is(await life.look(key), 'working', 'a line that is not whole');
    const got = await life.look(key);
    // seen red with the first text taken: line = done .../report.json, want commits=2 behind it
    assert.ok(got.kind === 'done' && got.line.endsWith('commits=2'), `line = ${JSON.stringify(got)}, want commits=2 behind it`);
  }],
  [[24], 'a worker that failed with no line is a failure once the line was waited for', async () => {
    const w = await world();
    const key = await w.started();
    w.orca.settles(w.dispatch(key), 'failed');
    is(await w.life.look(key), 'working', 'ended with no line yet');
    later(w, 16);
    const got = await w.life.look(key);
    is(got, 'failed', 'worker with no line');
    why(got, /no reply line/);
    assert.match(w.record(key).line!, /^failed: /);
  }],
  [[], 'a question comes out as data, and no clock runs while it waits', async () => {
    const w = await world();
    const key = await w.started({ role: 'reviewer' });
    w.writes(key, { status: 'question', question: 'A or B?' });
    w.ends(key, 'question');
    const got = await w.life.look(key);
    // a line that is handed on is judged, and the judging of a reviewer takes `reviewed` only
    const judged = got.kind === 'done' && !got.line.startsWith('reviewed ') ? 'failed' : got.kind;
    assert.equal(judged, 'asking', `reviewer with a question = ${judged}, want asking`);
    assert.ok(got.kind === 'asking');
    assert.deepEqual([got.who, got.question, got.since], [{ unit: 'T1', role: 'reviewer' }, 'A or B?', new Date(w.orca.time).toISOString()]);
    assert.ok(w.orca.workers[0]!.released, 'the place is not free');
    later(w, 100_000);
    is(await w.driver().look(key), 'asking', 'question after a day');
  }],
  [[48], 'a report behind a link or junction is not read', async () => {
    const w = await world();
    const key = await w.started();
    const elsewhere = temp();
    writeFileSync(join(elsewhere, 'report.json'), JSON.stringify({ question: 'planted?' }));
    mkdirSync(dirname(dirname(w.report(key))), { recursive: true });
    symlinkSync(elsewhere, dirname(w.report(key)), 'junction');
    w.ends(key, 'question');
    const got = await w.life.look(key);
    is(got, 'failed', 'question behind a junction');
    assert.doesNotMatch(JSON.stringify(got), /planted/);
    assert.equal(w.record(key).report, null);
  }],
  [[20], 'the answer goes once to the same session, also over a cut, and takes the question with it', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    const first = w.dispatch(key);
    // done by Orca, and the driver dies before it hears so
    const dies: Host = { ...w.host, followUp: async (...args) => {
      await w.host.followUp(...args);
      throw new HostError('down', 'the driver died');
    } };
    await assert.rejects(w.driver(dies).answer(key, 'B'), /died/);
    is(await w.driver().look(key), 'working', 'answered worker');
    assert.equal(w.orca.workers.length, 2, `workers = ${w.orca.workers.length}, want 2: the answer was sent twice`);
    assert.notEqual(w.dispatch(key), first);
    assert.equal(w.dispatch(key), w.orca.workers[1]!.dispatch);
    for (const part of [/A or B\?/, /\bB\b/, /\/toy\/brief\.md/]) assert.match(w.sent('send'), part);
  }],
  [[20], 'a follow-up that Orca does not take is a failure, so that a new worker starts', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    w.orca.fail('orchestration send', { code: 'no_session', message: 'gone' });
    await w.life.answer(key, 'B');
    const got = await w.life.look(key);
    is(got, 'failed', 'answer that reached nobody');
    why(got, /gone/);
  }],
  [[21], 'the line a reopened worker wrote before is not its answer', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    assert.equal(await w.life.answer(key, 'B'), 'reopened');
    w.orca.settles(w.dispatch(key));
    is(await w.life.look(key), 'working', 'reopened worker with its old line only');
    w.orca.says(w.dispatch(key), w.line(key, 'done', ' commits=2'));
    is(await w.life.look(key), 'done', 'reopened worker with a new line');
  }],
  // control, with the reply lines counted: `builder that wrote 60 messages after its answer = failed, want done`
  [[21], 'an answer is found also after Orca has dropped the line that was judged before', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    await w.life.answer(key, 'B');
    w.orca.says(w.dispatch(key), ...Array<string>(60).fill('At work.'));
    w.ends(key, 'done', ' commits=2');
    await w.life.look(key);
    later(w, 16);
    const got = await w.life.look(key);
    assert.equal(got.kind, 'done', `builder that wrote 60 messages after its answer = ${got.kind}, want done: ${JSON.stringify(got)}`);
  }],
  // control, with the sentences counted: `worker told again after 60 messages = done, want sent back`
  [[], 'the sentence told anew counts also after Orca has dropped the one that was dealt with', async () => {
    const w = await world();
    const key = await w.started();
    w.orca.asks(w.dispatch(key), 'A or B?');
    const told = () => w.orca.worker(w.dispatch(key)).transcript.push({ role: 'user', blocks: [{ type: 'text', text: 'No one coordinates Run run_1 now' }] });
    told();
    w.ends(key);
    await w.life.look(key);
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    await w.life.answer(key, 'B');
    w.orca.says(w.dispatch(key), ...Array<string>(60).fill('At work.'));
    told();
    w.ends(key, 'done', ' commits=2');
    const got = await w.life.look(key);
    const seen = got.kind === 'working' ? `sent ${got.sent}` : got.kind;
    assert.equal(seen, 'sent back', `worker told again after 60 messages = ${seen}, want sent back`);
  }],
  // control, with the old line taken after the wait: `worker that crashed after its answer = asking, want failed`
  [[21], 'only a line written after the follow-up answers it, also when it is the same text', async () => {
    const w = await world();
    const asked = async () => {
      const key = await w.started();
      w.writes(key, { question: 'A or B?' });
      w.ends(key, 'question');
      await w.life.look(key);
      await w.life.answer(key, 'B');
      return key;
    };
    const key = await asked();
    w.writes(key, { question: 'C or D?' });
    w.ends(key, 'question');
    is(await w.life.look(key), 'asking', 'worker with a second question on the same line');
    await w.life.answer(key, 'C');
    w.orca.settles(w.dispatch(key), 'failed');
    await w.life.look(key);
    later(w, 16);
    const got = await w.life.look(key);
    is(got, 'failed', 'worker that crashed after its answer');
    why(got, /no reply line/);
  }],
  [[], 'a result that came after nobody coordinates is sent back once, and then a new worker starts', async () => {
    const w = await world();
    const key = await w.started();
    w.orca.asks(w.dispatch(key), 'A or B?');
    w.orca.closeTerminal(w.session.terminal);
    Object.assign(w.session, await w.host.open(w.session, 'a thread'));
    w.ends(key);
    let got = await w.life.look(key);
    assert.equal(got.kind === 'working' ? got.sent : got.kind, 'back', `worker that chose alone = ${got.kind}, want sent back`);
    assert.match(w.sent('send'), /take it back.*question/is);
    assert.doesNotMatch(w.sent('send'), SENTENCE);
    w.orca.says(w.dispatch(key), w.line(key, 'done', ' commits=2'));
    w.orca.settles(w.dispatch(key));
    got = await w.life.look(key);
    is(got, 'failed', 'worker that chose alone twice');
    why(got, /nobody coordinates/);
  }],
  [[], 'a worker that was sent back and asks is answered, and its next result is taken', async () => {
    const w = await world();
    const key = await w.started();
    const question = w.orca.asks(w.dispatch(key), 'A or B?');
    w.orca.worker(w.dispatch(key)).transcript.push({ role: 'user', blocks: [{ type: 'text', text: 'No one coordinates Run run_1 now' }] });
    w.ends(key);
    await w.life.look(key);
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    is(await w.life.look(key), 'asking', 'worker that was sent back');
    assert.ok(!w.orca.answered(question));
    await w.life.answer(key, 'B');
    w.ends(key, 'done', ' commits=2');
    is(await w.life.look(key), 'done', 'worker whose old choice was taken back');
  }],
  [[], 'an agent that never asked in Orca may write the sentence, and one that asked and was answered may finish', async () => {
    const w = await world();
    const key = await w.started();
    // it edits a file that holds the sentence
    w.orca.worker(w.dispatch(key)).transcript.push({ role: 'user', blocks: [{ type: 'tool-result', output: 'No one coordinates Run run_1 now' }] });
    w.ends(key);
    is(await w.life.look(key), 'done', 'worker that read the sentence in a file');
    const asked = await w.started({ unit: 'T2' });
    const question = w.orca.asks(w.dispatch(asked), 'A or B?');
    await w.host.answer(w.session, question, '/toy/a.md', '11111111-2222-4333-8444-555555555555');
    w.ends(asked);
    is(await w.life.look(asked), 'done', 'worker whose question was answered');
  }],
  [[], 'a worker that asks through Orca all the same is told at once to end with the question', async () => {
    const w = await world();
    const key = await w.started();
    const question = w.orca.asks(w.dispatch(key), 'A or B?');
    is(await w.life.look(key), 'working', 'worker that waits in Orca');
    assert.ok(w.orca.answered(question));
    assert.match(w.sent('reply'), /end your turn.*question/is);
    await w.life.look(key);
    assert.equal(w.orca.count('orchestration reply'), 1);
  }],
  [[26], 'a worker is not idle while its question in Orca has no answer', async () => {
    const w = await world();
    const key = await w.started();
    w.shows.set(w.dispatch(key), { activity: 'idle', waitingOnHuman: false });
    w.orca.asks(w.dispatch(key), 'A or B?');
    w.orca.fail('orchestration reply', ...Array(9).fill({ code: 'internal', message: 'no' }));
    for (let i = 0; i < 4; i++) {
      is(await w.life.look(key), 'working', 'worker with an open question');
      later(w, 61);
    }
  }],
  [[19], 'at a usage limit the clock stands and the caller is told until when; the council seat is stopped', async () => {
    const w = await world();
    const key = await w.started();
    const until = new Date(w.orca.time + 20_000_000).toISOString();
    w.orca.asks(w.dispatch(key), 'usage limit reached', 'escalation', { continuesAt: until });
    for (let i = 0; i < 3; i++) {
      later(w, 5000);
      const got = await w.life.look(key);
      assert.deepEqual(got.kind === 'working' && got.waits, { why: 'usage limit reached', until }, JSON.stringify(got));
    }
    assert.equal(w.orca.count('orchestration reply'), 0);
    later(w, 5_100);
    is(await w.life.look(key), 'working', 'worker after its limit ended');
    const seat = await w.started({ unit: 'council-review', role: 'reviewer', stopAtLimit: true });
    w.orca.asks(w.dispatch(seat), 'usage limit reached', 'escalation', { continuesAt: new Date(w.orca.time + 1000_000).toISOString() });
    const got = await w.life.look(seat);
    is(got, 'failed', 'council seat at its limit');
    why(got, /usage limit/);
    assert.equal(w.orca.worker(w.dispatch(seat)).state, 'stopped');
  }],
  [[19], 'a permission gets a no; where it can only be allowed the worker is stopped; in a phase it stays with the owner', async () => {
    const w = await world();
    const key = await w.started();
    w.orca.asks(w.dispatch(key), 'may I?', 'escalation', { approvalId: 'appr_1' });
    await w.life.look(key);
    await w.driver().look(key);
    assert.equal(w.orca.count('orchestration deny'), 1);
    assert.equal(w.orca.count('orchestration reply'), 0);
    w.orca.asks(w.dispatch(key), 'may I?', 'escalation', { approvalId: 'appr_2' });
    w.orca.fail('orchestration deny', { code: 'deny_unsupported', message: 'only allow' });
    const got = await w.life.look(key);
    is(got, 'failed', 'permission that cannot be refused');
    why(got, /permission.*only allow/);
    assert.equal(w.orca.workers[0]!.state, 'stopped');
    const phase = await world('owner');
    const own = await phase.started();
    phase.orca.asks(phase.dispatch(own), 'may I?', 'escalation', { approvalId: 'appr_1' });
    is(await phase.life.look(own), 'working', 'permission in a phase');
    assert.equal(phase.orca.count('orchestration deny'), 0);
  }],
  [[25], 'an idle worker has ended after two looks a window apart', async () => {
    const w = await world();
    const key = await w.started();
    w.shows.set(w.dispatch(key), { activity: 'idle', waitingOnHuman: false });
    is(await w.life.look(key), 'working', 'first idle look');
    later(w, 61);
    is(await w.life.look(key), 'working', 'idle for one window with no line: it may only have paused');
    later(w, 61);
    const got = await w.life.look(key);
    is(got, 'failed', 'silent worker');
    why(got, /no reply line/);
    assert.equal(w.orca.workers[0]!.state, 'stopped');
    const said = await w.started({ unit: 'T2' });
    w.shows.set(w.dispatch(said), { activity: 'idle', waitingOnHuman: false });
    w.orca.says(w.dispatch(said), w.line(said));
    await w.life.look(said);
    later(w, 61);
    is(await w.life.look(said), 'done', 'idle worker that wrote its line');
  }],
  [[27], 'a worker waits on a person unless Orca proves not', async () => {
    const w = await world();
    const key = await w.started();
    w.shows.set(w.dispatch(key), { activity: 'idle' });
    for (let i = 0; i < 4; i++) {
      is(await w.life.look(key), 'working', 'idle worker of which Orca says `unknown`');
      later(w, 61);
    }
  }],
  [[28], 'a session that exited with no end is judged by its last line', async () => {
    const w = await world();
    const key = await w.started();
    w.shows.set(w.dispatch(key), { liveness: 'exited' });
    w.orca.says(w.dispatch(key), w.line(key));
    is(await w.life.look(key), 'done', 'worker that exited');
  }],
  [[29], 'each role has its time, and past it the worker is stopped', async () => {
    for (const [role, minutes] of [['executor', 90], ['reviewer', 60], ['security-reviewer', 60], ['review-verifier', 15]] as const) {
      const w = await world();
      const key = await w.started({ role });
      await w.life.look(key);
      later(w, minutes * 60 - 1);
      is(await w.life.look(key), 'working', `${role} in its time`);
      later(w, 2);
      const got = await w.life.look(key);
      is(got, 'failed', `${role} past its time`);
      why(got, new RegExp(`past its limit of ${minutes * 60} s`));
      assert.equal(w.orca.workers[0]!.state, 'stopped');
    }
  }],
  [[30], 'a worker at work with no activity for 15 minutes is told once, and not stopped', async () => {
    const w = await world();
    const key = await w.started();
    w.shows.set(w.dispatch(key), { lastActivity: '14m ago' });
    assert.deepEqual(await w.life.look(key), { kind: 'working' });
    w.shows.set(w.dispatch(key), { lastActivity: '20m ago' });
    assert.deepEqual(await w.life.look(key), { kind: 'working', quiet: 20 });
    assert.deepEqual(await w.life.look(key), { kind: 'working' });
    assert.equal(w.orca.workers[0]!.state, 'ready');
  }],
  [[32], 'the clocks start anew in a new driver', async () => {
    const w = await world();
    const key = await w.started();
    await w.life.look(key);
    later(w, 100_000);
    const next = w.driver();
    is(await next.look(key), 'working', 'worker taken up after a day');
    later(w, 90 * 60 + 1);
    is(await next.look(key), 'failed', 'the same worker past its time');
  }],
  [[23], 'a worker that cannot be released keeps its place: nobody starts beside it', async () => {
    const w = await world();
    const key = await w.started();
    w.ends(key);
    w.orca.fail('orchestration worker-release', ...Array(6).fill({ code: 'internal', message: 'busy' }));
    const got = await w.life.look(key);
    is(got, 'stuck', 'worker that will not go');
    why(got, /busy/);
    assert.equal(w.orca.count('orchestration worker-release'), 3);
    await assert.rejects(w.started({ unit: 'T2' }), /T1.*busy/);
    assert.equal(w.orca.workers.length, 1);
    await w.started({ unit: 'T2' });
    is(await w.life.look(key), 'done', 'worker that went after all');
  }],
  [[], 'a driver killed between a start and its answer takes the worker back and starts no second one', async () => {
    const w = await world();
    const want = w.want();
    const dies: Host = { ...w.host, start: async (...args) => {
      await w.host.start(...args);
      throw new HostError('down', 'the driver died');
    } };
    await assert.rejects(w.driver(dies).start(want), /died/);
    assert.equal(w.record('T1/1').dispatch, null);
    const key = await w.driver().start(want);
    assert.equal(w.orca.workers.length, 1, `workers started = ${w.orca.workers.length}, want 1`);
    assert.equal(w.orca.count('orchestration worker-start'), 1);
    assert.equal(w.dispatch(key), w.orca.workers[0]!.dispatch);
    // a cut before Orca had it: the same number is asked
    const second = w.want({ unit: 'T2' });
    const never: Host = { ...w.host, start: async () => {
      throw new HostError('down', 'the driver died');
    } };
    await assert.rejects(w.driver(never).start(second), /died/);
    const request = w.record('T2/1').request;
    await w.driver().start(second);
    assert.equal(w.record('T2/1').request, request);
    assert.ok(w.orca.calls.some((call) => call.args.includes(request)));
  }],
  [[], 'a start that Orca refuses is a failure of that worker', async () => {
    const w = await world();
    w.orca.fail('orchestration worker-start', { code: 'bad_model', message: 'no such model' });
    const key = await w.started();
    const got = await w.life.look(key);
    is(got, 'failed', 'refused start');
    why(got, /no such model/);
  }],
  [[], 'a stop after a follow-up that was not answered ends the agent that it made', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    const dies: Host = { ...w.host, followUp: async (...args) => {
      await w.host.followUp(...args);
      throw new HostError('down', 'the driver died');
    } };
    await assert.rejects(w.driver(dies).answer(key, 'B'), /died/);
    is(await w.driver().stop(key), 'stopped', 'stopped worker');
    const live = w.orca.workers.filter((worker) => worker.state === 'ready').length;
    assert.equal(live, 0, `live agents after the stop = ${live}, want 0`);
  }],
  // control, with the follow-up sent again unasked: `agents in the worktree after a restart = 2, want 1`
  [[], 'a follow-up that Orca no longer knows by its number is not made twice', async () => {
    for (const fresh of [false, true]) {
      const w = await world();
      const key = await w.started();
      w.writes(key, { question: 'A or B?' });
      w.ends(key, 'question');
      await w.life.look(key);
      const dies: Host = { ...w.host, followUp: async (...args) => {
        await w.host.followUp(...args);
        throw new HostError('down', 'the driver died');
      } };
      await assert.rejects(w.driver(dies).answer(key, 'B'), /died/);
      w.orca.replays.clear();
      // a session that could not be reopened holds none of the old lines
      if (fresh) w.orca.workers.at(-1)!.transcript = [];
      is(await w.driver().look(key), 'working', 'answered worker');
      const live = w.orca.workers.filter((worker) => worker.state === 'ready').length;
      assert.equal(live, 1, `agents in the worktree after a restart = ${live}, want 1`);
      w.ends(key, 'done', ' commits=2');
      is(await w.driver().look(key), 'done', `the agent that was taken, ${fresh ? 'a new' : 'the same'} chat`);
    }
  }],
  // control, with the open follow-up sent: `agents started by a stop = 1, want 0`
  [[], 'a stop drops a follow-up that never arrived', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { question: 'A or B?' });
    w.ends(key, 'question');
    await w.life.look(key);
    const dies: Host = { ...w.host, followUp: async () => {
      throw new HostError('down', 'the driver died');
    } };
    await assert.rejects(w.driver(dies).answer(key, 'B'), /died/);
    const before = w.orca.workers.length;
    is(await w.driver().stop(key), 'stopped', 'stopped worker');
    const made = w.orca.workers.length - before;
    assert.equal(made, 0, `agents started by a stop = ${made}, want 0`);
    assert.equal(w.record(key).send, undefined);
  }],
  [[], 'a stopped worker leaves its worktree and report, and a copy of the report', async () => {
    const w = await world();
    const key = await w.started();
    w.writes(key, { status: 'done' });
    writeFileSync(join(w.record(key).worktree, 'work.ts'), 'half done');
    is(await w.life.stop(key), 'stopped', 'stopped worker');
    assert.equal(w.orca.workers[0]!.state, 'stopped');
    assert.ok(w.orca.workers[0]!.released);
    assert.ok(existsSync(join(w.record(key).worktree, 'work.ts')) && existsSync(w.report(key)));
    assert.ok(existsSync(w.record(key).report!));
    is(await w.driver().look(key), 'stopped', 'the same worker after a cut');
  }],
];

for (const [rules, name, check] of CASES) test(rules.length ? `rule ${rules.join(', ')}: ${name}` : name, check);

test('every rule that is owed has a case', () => {
  const have = [...new Set(CASES.flatMap(([rules]) => rules))].sort((a, b) => a - b);
  console.log(`rules with a case: ${have.join(' ')}`);
  assert.deepEqual(have, OWED);
});
