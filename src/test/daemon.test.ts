// The daemon and its drivers against the toy Orca, GitHub and steps over a real git repository. Rounds and drivers run in
// memory; only the case that kills the daemon starts real processes: this file again, as daemon or driver by ROLE.
//
// Controls, each seen red with the rule broken in src/daemon/:
//   a driver that waits for a held lock: `thread led again after its end = 1, want 0`
//   a driver not started apart, the daemon ended with all that it started: `thread after the daemon was killed = stopped, want running`
//   the request removed before its event is written: `requests after the cut = 0, want 1`
//   an answer not handed on: `thread after its answer = waiting, want running`
//   the same wait after each failure: `drivers a minute after the second failure = 1, want 0`
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { daemon as daemonCommand } from '../commands/daemon.ts';
import { factory } from '../commands/factory.ts';
import { round, serve, type Started } from '../daemon/daemon.ts';
import { drive, lockOf, movable, shown, type DriverTools, type Led } from '../daemon/driver.ts';
import { submit, takeRequests } from '../daemon/requests.ts';
import { addEvent, planFolder, readEvents, readThread, requestsFolder, tell, threadFolder, writeThread, type Event } from '../daemon/store.ts';
import { github } from '../github/github.ts';
import type { Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { hold, isHeld } from '../system/locks.ts';
import { isAlive, startWithFiles } from '../system/processes.ts';
import { turn, unitOf } from './toys/agent.ts';
import { ToyGitHub } from './toys/github.ts';
import { ToyOrca } from './toys/orca.ts';
import { git, gitWork, ToySteps, withWorktrees } from './toys/steps.ts';

const ROLE = process.env.APEX_TEST_ROLE;
const SELF = import.meta.filename;

/** What a driver works with here. `does` is what the agent of a unit does in place of its task; `idle` agents never end. */
function toys(dir: string, main: string, { does = {} as Record<string, 'asks' | 'limited'>, idle = false, real = false } = {}) {
  const orca = new ToyOrca();
  const toyHost = orcaHost({ run: orca.run, now: orca.now, sleep: orca.sleep, home: '/toy/home', env: {} });
  const host = withWorktrees(toyHost, main, join(dir, 'trees'));
  const hub = new ToyGitHub();
  // the draft that the gate leaves for the branch of each thread
  hub.pulls = ['t1', 't2'].map((id, i) => ({ number: 5 + i, url: 'u', state: 'OPEN', isDraft: true, headRefName: `factory/${id}`, headRefOid: 'x', baseRefName: 'main', isCrossRepository: false }));
  let steps: ToySteps | undefined;
  const world = { orca, host, hub, idle, steps: () => steps! };

  const limits = new Map<string, number>();
  async function act(): Promise<void> {
    for (const worker of orca.workers) {
      if (worker.state !== 'ready' || world.idle) continue;
      const unit = unitOf(worker);
      if (does[unit] === 'limited') {
        delete does[unit];
        const until = orca.now() + 60_000;
        orca.asks(worker.dispatch, 'usage limit reached', 'escalation', { continuesAt: new Date(until).toISOString() });
        limits.set(worker.dispatch, until);
      }
      if (orca.now() < (limits.get(worker.dispatch) ?? 0)) continue;
      const asks = does[unit] === 'asks';
      if (asks) delete does[unit];
      await turn(orca, gitWork, worker, asks ? { asks: 'A or B?' } : {});
    }
  }

  const tools = (id: string, home: string) => async (): Promise<DriverTools> => ({
    host,
    command: (repo) => {
      steps ??= new ToySteps(repo, join(main, '.git', 'apex'), planFolder(home, main, id), { waves: [['T1']] });
      return steps.command;
    },
    github: (repo) => github(repo, hub.run),
    now: real ? Date.now : orca.now,
    sleep: async (ms) => {
      if (real) await pause(50);
      else orca.time += ms;
      await act();
    },
    admit: async () => ({ admitted: true, commits: 1 }),
    claudeHome: dir,
  });
  return { ...world, world, tools };
}

if (ROLE === 'daemon') {
  const home = process.env.APEX_DAEMON_HOME!;
  // the start is the real one: it takes the driver from the thread's version folder
  await serve(home, { sleep: () => pause(50) });
} else if (ROLE === 'driver') {
  const home = process.env.APEX_DAEMON_HOME!;
  const dir = process.env.APEX_TEST_DIR!;
  const folder = process.argv[3]!;
  writeFileSync(join(dir, 'driver.pid'), `${process.pid}`);
  const thread = (await readThread(folder)) as unknown as Led;
  await drive(home, folder, toys(dir, thread.main, { idle: true, real: true }).tools(thread.id, home));
} else {
  tests();
}

function tests(): void {
  const made: string[] = [];
  after(() => made.forEach((path) => rmSync(path, { recursive: true, force: true, maxRetries: 10 })));

  async function world(options: Parameters<typeof toys>[2] = {}) {
    const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-daemon-')));
    made.push(dir);
    writeFileSync(join(dir, 'gitconfig'), '');
    Object.assign(process.env, {
      HOME: dir, USERPROFILE: dir, CLAUDE_CONFIG_DIR: dir, GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1',
      GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.com', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.com',
      APEX_DAEMON_HOME: join(dir, 'home'), APEX_TEST_DIR: dir,
    });
    const main = join(dir, 'repo');
    mkdirSync(main);
    await git(main, 'init', '-q', '-b', 'main');
    writeFileSync(join(main, '.gitignore'), '.apex-agent/\n.apex/\n.claude/\n');
    await git(main, 'add', '.');
    await git(main, 'commit', '-q', '-m', 'first');
    // as a clone has it
    await git(main, 'update-ref', 'refs/remotes/origin/main', 'HEAD');
    await git(main, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/main');
    const home = join(dir, 'home');
    const toy = toys(dir, main, options);

    /** a plan made by hand and the request to build it, as `factory build` leaves them */
    async function asked(id: string, apex = join(import.meta.dirname, '../..')): Promise<string> {
      mkdirSync(planFolder(home, main, id), { recursive: true });
      writeFileSync(join(planFolder(home, main, id), 'plan.md'), 'a plan\n');
      await submit(home, { kind: 'build', main, thread: id, apex });
      return threadFolder(home, main, id);
    }
    const lead = (id: string) => drive(home, threadFolder(home, main, id), toy.tools(id, home));
    const thread = async (id: string) => (await readThread(threadFolder(home, main, id))) as unknown as Led;
    return { ...toy, dir, main, home, asked, lead, thread };
  }

  async function until(what: string, holds: () => boolean | Promise<boolean>): Promise<void> {
    for (let tries = 0; tries < 400; tries++) {
      if (await holds()) return;
      await pause(50);
    }
    assert.fail(`never: ${what}`);
  }

  const requests = (home: string) => readdirSync(requestsFolder(home)).filter((name) => name.endsWith('.json')).length;

  test('a request is one event, also when the daemon is cut while it takes it', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home, async () => {
      throw new Error('cut');
    });
    assert.equal(requests(w.home), 1, `requests after the cut = ${requests(w.home)}, want 1`);
    const name = readdirSync(requestsFolder(w.home))[0]!;
    const text = readFileSync(join(requestsFolder(w.home), name), 'utf8');
    await takeRequests(w.home);
    // cut after the event was written and before the file went
    writeFileSync(join(requestsFolder(w.home), name), text);
    await takeRequests(w.home);
    assert.deepEqual((await readEvents(folder)).map((event) => event.type), ['request.build']);
    assert.equal(requests(w.home), 0);
    assert.equal((await w.thread('t1')).status, 'queued');
  });

  test('a request that cannot be used is put aside and holds up no other', async () => {
    const w = await world();
    await submit(w.home, { kind: 'stop', main: w.main, thread: 'nobody' });
    await submit(w.home, { kind: 'build', main: w.main, thread: '../out', apex: 'x' });
    await w.asked('t1');
    await takeRequests(w.home);
    assert.equal(requests(w.home), 0);
    assert.equal(readdirSync(requestsFolder(w.home)).filter((name) => name.endsWith('.bad')).length, 2);
    assert.equal((await w.thread('t1')).status, 'queued');
  });

  // control, with the first failure left to end the round of requests: `stop of the second thread = not taken, want taken`
  test('a request that cannot be taken now holds up its own thread and no other', async () => {
    const w = await world();
    const first = await w.asked('t1');
    const second = await w.asked('t2');
    await takeRequests(w.home);
    // by their names they are taken in this order
    const put = (n: number, kind: 'stop' | 'build', thread: string) =>
      writeFileSync(join(requestsFolder(w.home), `${n}.json`), JSON.stringify({ kind, main: w.main, thread, apex: 'x' }));
    put(1, 'stop', 't1');
    put(2, 'stop', 't2');
    put(3, 'build', 't1');
    const busy: typeof addEvent = async (folder, event) => {
      if (folder === first && event.type === 'request.stop') throw new Error('busy');
      return addEvent(folder, event);
    };
    await takeRequests(w.home, busy).catch(() => undefined);
    const stopped = (await readEvents(second)).some((event) => event.type === 'request.stop') ? 'taken' : 'not taken';
    assert.equal(stopped, 'taken', `stop of the second thread = ${stopped}, want taken`);
    // a later request of the same thread would overtake the one that waits
    assert.deepEqual(readdirSync(requestsFolder(w.home)).sort(), ['1.json', '3.json']);
    await takeRequests(w.home);
    assert.deepEqual((await readEvents(first)).map((event) => event.type), ['request.build', 'request.stop', 'request.build']);
  });

  test('one driver for each thread, and a living one is left alone', async () => {
    const w = await world();
    const folders = [await w.asked('t1'), await w.asked('t2')];
    const starts: string[] = [];
    const start = async (folder: string) => {
      starts.push(folder);
      return process.pid;
    };
    const started: Started = new Map();
    await round(w.home, started, start);
    await round(w.home, started, start);
    assert.deepEqual(starts.sort(), folders.sort(), 'one start for each thread');
    // a daemon that comes back knows no number: the lock says that the driver lives
    const locks = await Promise.all(folders.map((folder) => hold(lockOf(folder))));
    let at = performance.now();
    await round(w.home, new Map(), start);
    const rounded = performance.now() - at;
    // two runs compared: a probe that waits for a holder takes its whole wait, and the round waits for none
    at = performance.now();
    for (const folder of folders) assert.equal(isHeld(lockOf(folder)), true);
    const waited = performance.now() - at;
    locks.forEach((lock) => lock.close());
    assert.ok(rounded < waited / 2, `a round over two held threads = ${Math.round(rounded)} ms, two waiting probes = ${Math.round(waited)} ms`);
    assert.equal(starts.length, 2, `drivers started beside a living one = ${starts.length - 2}, want 0`);
    // one that cannot be read is left
    writeFileSync(join(folders[0]!, 'thread.json'), 'not json');
    await round(w.home, new Map(), start);
    assert.deepEqual(starts.slice(2), [folders.sort()[1]]);
  });

  // control, with the number trusted for good: `drivers for a thread whose driver's number another program has = 0, want 1`
  test('the number of a driver counts only until it can hold its lock', async () => {
    const w = await world();
    await w.asked('t1');
    let starts = 0;
    // the number of a program that lives and holds no lock of the thread
    const start = async () => (starts++, process.pid);
    const started: Started = new Map();
    await round(w.home, started, start, () => 1_000);
    await round(w.home, started, start, () => 10_000);
    assert.equal(starts, 1, `drivers started before the first can hold its lock = ${starts}, want 1`);
    await round(w.home, started, start, () => 12_000);
    assert.equal(starts - 1, 1, `drivers for a thread whose driver's number another program has = ${starts - 1}, want 1`);
  });

  test('a driver that finds the lock of its thread held ends at once', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    const first = await hold(lockOf(folder));
    const second = w.lead('t1');
    const early = await Promise.race([second, pause(2000, 'waits')]);
    first.close();
    const led = (await second) === 'held' ? 0 : 1;
    assert.equal(led, 0, `thread led again after its end = ${led}, want 0`);
    assert.equal(early, 'held');
  });

  test('a second daemon ends at once', async () => {
    const w = await world();
    mkdirSync(w.home, { recursive: true });
    const first = await hold(join(w.home, 'daemon.lock'));
    const stop = new AbortController();
    const second = serve(w.home, { signal: stop.signal });
    const early = await Promise.race([second, pause(2000, 'runs')]);
    stop.abort();
    first.close();
    assert.equal(early, false, 'the second daemon did not end at once');
  });

  test('a thread goes from a request to the posted record, and leaves no plan and no sender', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    assert.equal(await w.lead('t1'), 'done', JSON.stringify(await w.thread('t1')));
    const thread = await w.thread('t1');
    const kinds = thread.runs.map((run) => run.kind);
    assert.deepEqual(kinds, ['build', 'review'], `runs of the thread = ${JSON.stringify(thread.runs)}, want a list of a build and a review`);
    assert.equal(w.steps().count('wave', 'close'), 1);
    assert.equal((await git(thread.tree!.path!, 'branch', '--show-current')).out, 'factory/t1');
    assert.ok(existsSync(join(thread.tree!.path!, 'T1')), 'the work is not on the thread’s branch');
    assert.ok(!existsSync(planFolder(w.home, w.main, 't1')), 'the plan is still there');
    assert.equal([...w.orca.terminals.values()].filter((terminal) => terminal.open).length, 0, 'the sender is open');
    assert.equal(await shown(folder, thread), 'done');
    assert.equal(await w.lead('t1'), 'idle');
  });

  test('a thread’s workspace whose creation was cut is known to the host again', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    const tools = w.tools('t1', w.home);
    let cut = true;
    const cutting = async () => {
      const got = await tools();
      return { ...got, host: { ...got.host, workspaceCreate: async (wanted: Parameters<Host['workspaceCreate']>[0]) => {
        const made = await got.host.workspaceCreate(wanted);
        if (!cut) return made;
        cut = false;
        throw new Error('cut');
      } } };
    };
    await drive(w.home, folder, cutting);
    const { fault, ...thread } = await w.thread('t1');
    assert.equal(fault?.why, 'cut');
    // the next driver does not wait out the fault
    await writeThread(folder, { ...thread });
    await drive(w.home, folder, cutting);
    assert.ok((await w.thread('t1')).tree!.id, 'the thread’s workspace has no number of the host, so it cannot be removed through it');
  });

  test('a question waits, and its answer is handed to the agent that asked', async () => {
    const w = await world({ does: { T1: 'asks' } });
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    assert.equal(await w.lead('t1'), 'waiting', JSON.stringify(await w.thread('t1')));
    assert.equal((await w.thread('t1')).question!.question, 'A or B?');
    const starts: string[] = [];
    await round(w.home, new Map(), async (at) => (starts.push(at), process.pid));
    assert.deepEqual(starts, [], 'a thread that waits was started');

    // a question that the worker asked since the one the answer is for gets none
    const asked = await w.thread('t1');
    await writeThread(folder, { ...asked, question: { ...asked.question!, since: 'earlier' } });
    await submit(w.home, { kind: 'answer', main: w.main, thread: 't1', since: 'earlier', text: 'take B\n' });
    await takeRequests(w.home);
    assert.equal(await w.lead('t1'), 'waiting');
    assert.equal(w.orca.messages.length, 0, 'an answer to an older question was sent');

    const { since } = (await w.thread('t1')).question!;
    await submit(w.home, { kind: 'answer', main: w.main, thread: 't1', since, text: 'take B\n' });
    w.world.idle = true;
    let led: Promise<unknown> | undefined;
    await round(w.home, new Map(), async () => ((led = w.lead('t1')), process.pid));
    assert.ok(led, 'the answer started no driver');
    let over = false;
    void led.then(() => (over = true));
    await until('a follow-up, or the end of the driver', () => over || w.orca.messages.length > 0);
    const now = await shown(folder, await w.thread('t1'));
    assert.equal(now, 'running', `thread after its answer = ${now}, want running`);
    assert.match(readFileSync(w.orca.messages[0]!.body, 'utf8'), /take B/);
    w.world.idle = false;
    assert.equal(await led, 'done', JSON.stringify(await w.thread('t1')));
  });

  // control, with the answer not matched to its question: `answer to the first question given to the second = sent, want put aside`
  test('an answer to a question that is no longer the open one is put aside and told', async () => {
    const does: Record<string, 'asks'> = { T1: 'asks' };
    const w = await world({ does });
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    assert.equal(await w.lead('t1'), 'waiting');
    const first = (await w.thread('t1')).question!.since;
    const answer = (text: string) => submit(w.home, { kind: 'answer', main: w.main, thread: 't1', since: first, text });
    await answer('take B');
    await takeRequests(w.home);
    does.T1 = 'asks';
    assert.equal(await w.lead('t1'), 'waiting', JSON.stringify(await w.thread('t1')));
    assert.notEqual((await w.thread('t1')).question!.since, first);
    assert.equal(w.orca.messages.length, 1);

    await answer('take A');
    await takeRequests(w.home);
    await w.lead('t1');
    const got = w.orca.messages.length > 1 ? 'sent' : 'put aside';
    assert.equal(got, 'put aside', `answer to the first question given to the second = ${got}, want put aside`);
    assert.equal(readdirSync(requestsFolder(w.home)).filter((name) => name.endsWith('.bad')).length, 1);
    const notes = (await readEvents(folder)).filter((event) => event.type === 'note');
    assert.match(JSON.stringify(notes.at(-1)?.payload), /no longer the open one/);
    // recorded while the driver wrote its next question: it is not taken for that one
    await addEvent(folder, { type: 'request.answer', version: 1, source: 'request', idempotency_key: 'late', payload: { since: first, text: 'take A' } });
    assert.equal(await w.lead('t1'), 'idle', 'an answer to an older question moves the thread');
    assert.equal(w.orca.messages.length, 1);
  });

  test('a stop ends the agents and the thread, until it is asked to build again', async () => {
    const w = await world({ idle: true });
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    const led = w.lead('t1');
    await until('a worker', () => w.orca.workers.length > 0);
    await submit(w.home, { kind: 'stop', main: w.main, thread: 't1' });
    await takeRequests(w.home);
    assert.equal(await led, 'stopped');
    assert.ok(w.orca.workers.every((worker) => worker.state !== 'ready'), 'an agent still works');
    assert.equal(await w.lead('t1'), 'idle');
    assert.equal(await shown(folder, await w.thread('t1')), 'stopped');
    await w.asked('t1');
    const starts: string[] = [];
    await round(w.home, new Map(), async (at) => (starts.push(at), process.pid));
    assert.deepEqual(starts, [folder]);
  });

  test('a driver that fails says why, and each time waits longer for the next', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    const fails = () => drive(w.home, folder, async () => {
      throw new Error('no python');
    });
    /** how many drivers a round starts when the last failure is `seconds` old */
    async function startedAfter(seconds: number): Promise<number> {
      const thread = await w.thread('t1');
      await writeThread(folder, { ...thread, fault: { ...thread.fault!, at: Date.now() - seconds * 1000 } });
      let starts = 0;
      await round(w.home, new Map(), async () => (starts++, process.pid));
      return starts;
    }
    await fails();
    assert.equal((await w.thread('t1')).fault!.why, 'no python');
    assert.deepEqual([await startedAfter(0), await startedAfter(61)], [0, 1]);
    await fails();
    const early = await startedAfter(61);
    assert.equal(early, 0, `drivers a minute after the second failure = ${early}, want 0`);
    assert.equal(await startedAfter(121), 1);
  });

  // control, with the wait looked at first: `movable with a stop during the wait = false, want true`
  test('a stop and an answer are heard while a thread waits after a failure', () => {
    const event = (type: string, payload = {}) => ({ type, payload }) as unknown as Event;
    const build = event('request.build');
    const fault = { why: 'x', at: 1000, times: 7, after: 1 };
    const thread = (status: Led['status']) => ({
      id: 't1', main: '', apex: '', status, runs: [], fault,
      question: { run: 'r', worker: 'w', who: { unit: 'T1', role: 'executor' }, question: 'q', since: 's', after: 1 },
    }) as Led;
    const stopped = movable(thread('running'), [build, event('request.stop')], 2000);
    assert.equal(stopped, true, `movable with a stop during the wait = ${stopped}, want true`);
    assert.equal(movable(thread('waiting'), [build, event('request.answer', { since: 's', text: 'B' })], 2000), true, 'an answer during the wait is not heard');
    assert.equal(movable(thread('running'), [build], 2000), false, 'a driver starts during the wait with nothing asked');
    // one that the failed driver had seen starts no other before the wait is over
    const seen = { ...thread('running'), fault: { ...fault, after: 2 } };
    assert.equal(movable(seen, [build, event('request.stop')], 2000), false, 'a stop already heard starts a driver again');
  });

  // control, with the failure of the close left to the driver: `fault after a sender that cannot be closed = no close, want none`
  test('a sender that cannot be closed at the end of a driver is told and no fault', async () => {
    const w = await world();
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    const tools = w.tools('t1', w.home);
    await drive(w.home, folder, async () => {
      const got = await tools();
      return { ...got, host: { ...got.host, close: async () => {
        throw new Error('no close');
      } } };
    });
    const { status, fault } = await w.thread('t1');
    assert.equal(fault?.why, undefined, `fault after a sender that cannot be closed = ${fault?.why}, want none`);
    assert.equal(status, 'done');
    const notes = (await readEvents(folder)).filter((event) => event.type === 'note');
    assert.match(JSON.stringify(notes.at(-1)?.payload), /no close/);
  });

  // control, with HEAD as the last base: `base of a thread in such a clone = HEAD, want refused`
  test('a thread starts from the default branch of origin, never from what is checked out', async () => {
    const w = await world();
    await git(w.main, 'symbolic-ref', '--delete', 'refs/remotes/origin/HEAD');
    await git(w.main, 'commit', '-q', '--allow-empty', '-m', 'not pushed');
    await w.asked('t1');
    await w.asked('t2');
    await takeRequests(w.home);
    await w.lead('t1');
    const refused = await w.thread('t1');
    const base = refused.tree ? 'HEAD' : 'refused';
    assert.equal(base, 'refused', `base of a thread in such a clone = ${base}, want refused`);
    assert.equal(refused.status, 'needs-owner');
    assert.match(refused.why!, /project\.default_branch/);
    // with the branch named in the project's configuration, origin's is taken
    mkdirSync(join(w.main, '.claude'));
    writeFileSync(join(w.main, '.claude', 'apex.json'), JSON.stringify({ project: { default_branch: 'main' } }));
    await w.lead('t2');
    const { tree } = await w.thread('t2');
    assert.ok(tree, JSON.stringify(await w.thread('t2')));
    const log = (await git(w.main, 'log', '--format=%s', 'factory/t2')).out;
    assert.doesNotMatch(log, /not pushed/, 'a commit that nobody pushed is on the thread’s branch');
  });

  // control, with nothing told to the caller: `events of a thread whose builder waits at its limit = 0, want 1`
  test('a builder that waits at its usage limit is one event of the thread, and status shows it', async () => {
    const w = await world({ does: { T1: 'limited' } });
    const folder = await w.asked('t1');
    await takeRequests(w.home);
    assert.equal(await w.lead('t1'), 'done', JSON.stringify(await w.thread('t1')));
    const notes = (await readEvents(folder)).filter((event) => event.type === 'note');
    assert.equal(notes.length, 1, `events of a thread whose builder waits at its limit = ${notes.length}, want 1`);
    assert.match((notes[0]!.payload as { text: string }).text, /T1 .*usage limit/);
    const said: string[] = [];
    await daemonCommand(['status'], { out: (line) => void said.push(line) });
    assert.match(said.join('\n'), /t1  done .*usage limit/);
    // what an agent wrote reaches the terminal as text only
    await tell(folder, 'clear\u001b[2J the screen');
    said.length = 0;
    await daemonCommand(['status'], { out: (line) => void said.push(line) });
    assert.ok(!said.join('').includes('\u001b'), `a line of status holds an escape: ${JSON.stringify(said)}`);
  });

  test('a driver lives on when the daemon is killed with all that it started', async () => {
    const w = await world();
    // a version folder whose driver is this file with toys
    const version = join(w.dir, 'version');
    mkdirSync(join(version, 'src', 'daemon'), { recursive: true });
    writeFileSync(join(version, 'src', 'daemon', 'driver.ts'), `process.env.APEX_TEST_ROLE = 'driver';\nawait import(${JSON.stringify(pathToFileURL(SELF).href)});\n`);
    const folder = await w.asked('t1', version);
    const files = { stdout: join(w.dir, 'daemon.out'), stderr: join(w.dir, 'daemon.err') };
    const daemon = await startWithFiles(process.execPath, [SELF], files, { env: { ...process.env, APEX_TEST_ROLE: 'daemon' } });
    let driver = 0;
    try {
      await until('the driver leads', async () => existsSync(join(w.dir, 'driver.pid')) && !!isHeld(lockOf(folder)));
      driver = Number(readFileSync(join(w.dir, 'driver.pid'), 'utf8'));
      // its group where there are groups; on Windows what it did not start apart ends with it
      process.kill(process.platform === 'win32' ? daemon.pid : -daemon.pid, 'SIGKILL');
      await daemon.ended;
      await pause(500);
      const now = await shown(folder, await w.thread('t1'));
      assert.equal(now, 'running', `thread after the daemon was killed = ${now}, want running`);
      await submit(w.home, { kind: 'stop', main: w.main, thread: 't1' });
      await takeRequests(w.home);
      await until('the driver ends at the stop', () => !isAlive(driver));
      assert.equal((await w.thread('t1')).status, 'stopped', readFileSync(files.stderr, 'utf8'));
    } finally {
      for (const pid of [daemon.pid, driver]) if (pid && isAlive(pid)) process.kill(pid, 'SIGKILL');
    }
  });

  test('`factory build` keeps the plan, asks for it and starts the daemon', async () => {
    const w = await world();
    const source = join(w.dir, 'My plan.v2');
    mkdirSync(source);
    writeFileSync(join(source, 'plan.md'), 'a plan\n');
    let started = 0;
    const start = async () => (started++, undefined);
    assert.equal(await factory(['build', join(w.dir, 'nothing')], { cwd: w.main, start }), 2);
    // `w.dir` is no repository. Seen red: `build outside a repository = not in a git repository: ..., want 2`
    const outside = await factory(['build', source], { cwd: w.dir, start }).catch((error: Error) => error.message);
    assert.equal(outside, 2, `build outside a repository = ${outside}, want 2`);
    assert.equal(await factory(['build', source], { cwd: w.main, start }), 0);
    assert.equal(started, 1);
    await takeRequests(w.home);
    const ids: string[] = [];
    await round(w.home, new Map(), async (folder) => (ids.push(folder), process.pid));
    assert.equal(ids.length, 1);
    const thread = (await readThread(ids[0]!)) as unknown as Led;
    assert.match(thread.id, /^[0-9a-f]{6}-My-plan-v2$/);
    assert.equal(readFileSync(join(planFolder(w.home, w.main, thread.id), 'plan.md'), 'utf8'), 'a plan\n');
    // a daemon that cannot start leaves nothing asked
    assert.equal(await factory(['build', source], { cwd: w.main, start: async () => 'no gitleaks' }), 1);
    assert.equal(requests(w.home), 0);
  });

  test('`daemon start` says what is missing and `daemon status` what there is', async () => {
    const w = await world();
    const said: string[] = [];
    const path = process.env.PATH;
    const out = (line: string) => void said.push(line);
    process.env.PATH = join(w.dir, 'empty');
    try {
      assert.equal(await daemonCommand(['start'], { out, host: { missing: async () => 'Orca is not running' } }), 1);
    } finally {
      process.env.PATH = path;
    }
    for (const what of ['git', 'gh', 'gitleaks', 'Python', 'Orca is not running']) {
      assert.ok(said.join('\n').includes(what), `not named as missing: ${what} in ${said.join(' | ')}`);
    }
    await w.asked('t1');
    await takeRequests(w.home);
    said.length = 0;
    assert.equal(await daemonCommand(['status'], { out }), 0);
    assert.deepEqual(said, ['daemon: off', 't1  queued']);
    assert.equal(await daemonCommand(['stop'], { out }), 0);
    assert.equal(await daemonCommand(['status', 'x'], { out }), 2);
  });
}
