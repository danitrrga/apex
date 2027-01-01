// A build and a review from a plan to the posted record, against the toy Orca, the toy GitHub and the toy steps. The git is
// the toy in memory, and a real repository where git is the point. The group `cut` ends the driver at each step and at each start of a worker, and starts it again.
//
// Controls, each seen red with the rule broken in src/build/:
//   a step written down after it was done: `rounds used after the cut = 2, want 1` and `workers started = 5, want 7`
//   a cut merge left as it is: `exit of the next merge = 2, want 0`
//   no limit of rounds: `fix rounds = 9, want stopped at 3`
//   the names of the workers left out of state.json: `apex wave list --json names 0 workers, want 3`
//   the worktree of an unreleased worker removed: `worktrees of a worker that may still run = 0, want 1`
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { availableParallelism, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { after, describe, test } from 'node:test';
import { loop, type Job, type Result, type Tools } from '../build/loop.ts';
import { github } from '../github/github.ts';
import { HostError, type Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { hold } from '../system/locks.ts';
import { findPython, run } from '../system/programs.ts';
import { turn, unitOf } from './toys/agent.ts';
import { ToyGitHub } from './toys/github.ts';
import { MemoryGit } from './toys/git.ts';
import { ToyOrca } from './toys/orca.ts';
import { git, gitWork, ToySteps, withWorktrees, type Plan } from './toys/steps.ts';

const APEX = resolve(import.meta.dirname, '../..');
const made: string[] = [];
after(() => made.forEach((path) => rmSync(path, { recursive: true, force: true, maxRetries: 10 })));

class Cut extends Error {}

/** what the agent of a unit does, for each unit that does not commit a file of its own name and report done */
type Does = Record<string, 'conflicts' | 'asks' | 'strays'>;

async function world(plan: Plan, { parts = ['01-toy'], does = {} as Does, real = false, opened = true } = {}) {
  const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-loop-')));
  made.push(dir);
  writeFileSync(join(dir, 'gitconfig'), '');
  Object.assign(process.env, {
    HOME: dir, USERPROFILE: dir, CLAUDE_CONFIG_DIR: dir, GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1',
    GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.com', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.com',
  });
  const repo = join(dir, 'repo');
  mkdirSync(repo);
  const memory = real ? undefined : new MemoryGit();
  const work = memory ?? gitWork;
  if (memory) memory.init(repo, 'apex/phase', { shared: 'first\n' });
  else {
    await git(repo, 'init', '-q', '-b', 'main');
    writeFileSync(join(repo, '.gitignore'), '.apex-agent/\n.apex/\n.claude/\n');
    writeFileSync(join(repo, 'shared'), 'first\n');
    await git(repo, 'add', '.');
    await git(repo, 'commit', '-q', '-m', 'first');
    await git(repo, 'checkout', '-q', '-b', 'apex/phase');
  }
  const apex = join(repo, '.git', 'apex');
  const partDirs = parts.map((name) => join(repo, '.apex', 'milestones', 'v1', 'phases', name));
  partDirs.forEach((path) => mkdirSync(path, { recursive: true }));
  const orca = new ToyOrca();
  const toyHost = orcaHost({ run: orca.run, now: orca.now, sleep: orca.sleep, home: '/toy/home', env: {} });
  const host = memory ? memory.host(toyHost, join(dir, 'trees')) : withWorktrees(toyHost, repo, join(dir, 'trees'));
  const session = await host.open(undefined, 'a thread');
  const steps = new ToySteps(repo, apex, partDirs[0]!, plan, work);
  const hub = new ToyGitHub();
  steps.hub = hub;
  // `opened`: the branch has its pull request before anything runs
  if (opened) hub.pulls = [{ number: 5, url: 'u', state: 'OPEN', isDraft: true, headRefName: 'apex/phase', headRefOid: 'x', baseRefName: 'main', isCrossRepository: false }];

  /** each live agent of the toy does its work and ends its turn */
  const act = async () => {
    for (const worker of orca.workers) {
      if (worker.state !== 'ready') continue;
      const unit = unitOf(worker);
      const how = does[unit];
      // once: the next agent of the unit does its task
      if (how === 'asks' || how === 'strays') delete does[unit];
      await turn(orca, work, worker, { asks: how === 'asks' ? 'A or B?' : undefined, strays: how === 'strays', file: how === 'conflicts' ? 'shared' : undefined });
    }
  };

  const stopping = { now: false };
  /** a driver: each one is new and knows only what is on disk */
  const driver = (over: { host?: Host; command?: ToySteps['command']; meanwhile?: () => Promise<unknown>; told?: Tools['told'] } = {}) =>
    loop({
      host: over.host ?? host, command: over.command ?? steps.command, github: github(repo, hub.run), now: orca.now,
      sleep: async (ms) => {
        orca.time += ms;
        await over.meanwhile?.();
        await act();
      },
      stopped: async () => stopping.now, told: over.told, admit: async () => ({ admitted: true, commits: 1 }), claudeHome: dir, ...(memory ? { git: memory } : {}),
    });
  const job = (part = partDirs[0]!): Job => ({
    apex, repo, mainCheckout: repo, partDir: part, branch: 'apex/phase', thread: true, session,
  });
  const state = (id: string) => JSON.parse(readFileSync(join(apex, 'runs', id, 'state.json'), 'utf8'));
  const has = (file: string) => (memory ? file in memory.files(repo) : existsSync(join(repo, file)));
  const commits = async () => (memory ? memory.count(repo) : Number((await git(repo, 'rev-list', '--count', 'HEAD')).out));
  return { dir, repo, apex, partDirs, orca, host, hub, memory, steps, driver, job, state, stopping, has, commits };
}

type World = Awaited<ReturnType<typeof world>>;

const done = (got: Result) => assert.equal(got.kind, 'done', `${got.kind}: ${JSON.stringify(got)}`);

/** a build and then a review, the whole of a thread */
async function thread(w: World, part?: string): Promise<[Result, Result]> {
  const built = await w.driver().build(w.job(part));
  done(built);
  const reviewed = await w.driver().review(w.job(part));
  done(reviewed);
  return [built, reviewed];
}

// controls: with nothing told, `questions told = 0, want 1`; with a question told at the end of its group only, `agents at work
// when the question was told = 0, want 1`
test('a question is told the moment it comes, while the others go on', async () => {
  const w = await world({ waves: [['T1', 'T2']] }, { does: { T1: 'asks' } });
  const at: number[] = [];
  const told: string[] = [];
  let slow = true;
  const host: Host = { ...w.host, async look(agent) {
    const worker = w.orca.worker(agent);
    // the second builder is at work until the question has been told, or for long enough to see that it is not
    if (slow && /T2-\d+\.md$/.test(worker.brief)) return { idle: false, exited: false, waiting: false };
    return w.host.look(agent);
  } };
  let looks = 0;
  const got = await w.driver({
    host,
    meanwhile: async () => {
      if (++looks > 20) slow = false;
    },
    told: async ({ text }) => {
      told.push(text);
      at.push(slow ? 1 : 0);
      slow = false;
    },
  }).build(w.job());
  assert.equal(got.kind, 'asking', JSON.stringify(got));
  assert.equal(told.length, 1, `questions told = ${told.length}, want 1: ${told.join('; ')}`);
  assert.match(told[0]!, /T1 .*A or B\?/);
  assert.equal(at[0], 1, `agents at work when the question was told = ${at[0]}, want 1`);
});

// Git is the point of these. A git process is slow on Windows and each has a repository of its own, so they run side by side.
describe('with a real repository', { concurrency: true }, () => {
  test('a build and a review go from a plan to the posted record', async () => {
    const w = await world({ waves: [['T1', 'T2'], ['T3']] }, { real: true });
    const [built, reviewed] = await thread(w);
    for (const file of ['T1', 'T2', 'T3']) assert.ok(w.has(file), `${file} is not on the branch`);
    assert.equal(w.orca.workers.length, 4, 'three builders and one reviewer');
    assert.ok(w.orca.workers.every((worker) => worker.released));
    const close = w.steps.calls.find((call) => call[1] === 'close')!;
    assert.deepEqual(close.slice(4), ['--reuse', '--no-arm', '--pr', '5']);
    const state = w.state(built.run);
    assert.deepEqual([state.state, state.result.status, Object.keys(state.workers).length], ['done', 'done', 3]);
    assert.equal(w.state(reviewed.run).state, 'done');
    assert.equal((await git(w.repo, 'worktree', 'list')).out.split('\n').length, 1, 'a worktree is left');
    // asked again, a run that ended does nothing
    const calls = w.steps.calls.length;
    done(await w.driver().review({ ...w.job(), run: reviewed.run }));
    assert.equal(w.steps.calls.length, calls);
  });

  test('a conflict goes to a resolver and a red check to a fixer, and neither spends a review round', async () => {
    const w = await world({ waves: [['T1', 'T2']], red: true }, { does: { T1: 'conflicts', T2: 'conflicts' }, real: true });
    done(await w.driver().build(w.job()));
    const units = w.orca.workers.map((worker) => /([^\\/]+)-\d+\.md$/.exec(worker.brief)![1]!);
    assert.deepEqual(units, ['T1', 'T2', 'resolve-1', 'fix-2']);
    assert.equal(w.steps.count('wave', 'fix'), 2);
    assert.equal(w.steps.rounds, 0);
  });

  // control, with the reason on the command line: `round for a reason that begins with a dash = exit 2, want 0`
  test('a reason that begins with a dash reaches `wave fix` and the round is granted', async () => {
    const w = await world({ waves: [['T1']], red: true }, { real: true });
    const python = await findPython();
    assert.ok(python, 'python is not installed');
    let exit: number | undefined;
    const command: ToySteps['command'] = async (words, files) => {
      if (words[1] === 'fix') {
        const ran = await run(python, [join(APEX, 'bin', 'apex'), ...words], { cwd: w.repo, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
        writeFileSync(files.stdout, ran.stdout);
        writeFileSync(files.stderr, ran.stderr);
        exit = ran.code;
        return { pid: 4_000_000, ended: Promise.resolve(ran.code) };
      }
      const got = await w.steps.command(words, files);
      if (words[1] !== 'merge') return got;
      const result = JSON.parse(readFileSync(files.stdout, 'utf8'));
      if (result.next === 'fix') writeFileSync(files.stdout, JSON.stringify({ ...result, why: '--why=the base moved' }));
      return got;
    };
    const got = await w.driver({ command }).build(w.job());
    assert.equal(exit, 0, `round for a reason that begins with a dash = exit ${exit}, want 0`);
    done(got);
  });

  test('the worktree of a worker that cannot be released stays: it may still be running', async () => {
    const w = await world({ waves: [['T1']] }, { real: true });
    done(await w.driver().build(w.job()));
    w.orca.fail('orchestration worker-release', ...Array(30).fill({ code: 'internal', message: 'busy' }));
    const got = await w.driver().review(w.job());
    assert.equal(got.kind, 'needs-owner', JSON.stringify(got));
    const trees = (await git(w.repo, 'worktree', 'list')).out.split('\n').length - 1;
    assert.equal(trees, 1, `worktrees of a worker that may still run = ${trees}, want 1`);
  });

  test('a change to the shared git setup stops the thread and names it', async () => {
    const w = await world({ waves: [['T1']] }, { real: true });
    const host: Host = { ...w.host, start: async (...args) => {
      await git(w.repo, 'config', 'core.hooksPath', 'elsewhere');
      return w.host.start(...args);
    } };
    const got = await w.driver({ host }).build(w.job());
    assert.equal(got.kind, 'needs-owner', JSON.stringify(got));
    assert.match(got.kind === 'needs-owner' ? got.why : '', /core\.hookspath/i);
  });

  test('a change to the shared git setup made after an answer stops the run', async () => {
    const w = await world({ waves: [['T1']] }, { does: { T1: 'asks' }, real: true });
    const asked = await w.driver().build(w.job());
    assert.ok(asked.kind === 'asking', JSON.stringify(asked));
    const host: Host = { ...w.host, followUp: async (...args) => {
      await git(w.repo, 'config', 'core.hooksPath', 'elsewhere');
      return w.host.followUp(...args);
    } };
    const got = await w.driver({ host }).build({ ...w.job(), run: asked.run, answer: { worker: asked.worker, text: 'B' } });
    assert.equal(got.kind, 'needs-owner', `run with core.hooksPath changed after the answer = ${got.kind}, want needs-owner`);
  });

  test('a merge that a cut left unfinished is ended before the next one', async () => {
    const w = await world({ waves: [['T1']] }, { real: true });
    let cut = true;
    const command: ToySteps['command'] = async (words, files) => {
      if (cut && words.includes('--branches')) {
        cut = false;
        await git(w.repo, 'merge', '--no-ff', '--no-commit', words[words.indexOf('--branches') + 1]!);
        throw new Cut();
      }
      return w.steps.command(words, files);
    };
    const first = await w.driver({ command }).build(w.job()).catch((error: Error) => error);
    assert.ok(first instanceof Cut, `the driver that is cut = ${first instanceof Error ? first.stack : JSON.stringify(first)}, want cut`);
    const got = await w.driver({ command }).build(w.job());
    assert.equal(got.kind, 'done', `exit of the next merge = 2, want 0: ${JSON.stringify(got)}`);
  });

  // control, with the start asked of git: `review from = the base on main, want the one on develop`
  test('a review starts at the base that `wave merge` gives, with the project’s default branch', async () => {
    const w = await world({ waves: [] }, { real: true });
    const commit = async (message: string) => {
      await git(w.repo, 'commit', '-q', '--allow-empty', '-m', message);
      return (await git(w.repo, 'rev-parse', 'HEAD')).out;
    };
    const onMain = (await git(w.repo, 'rev-parse', 'HEAD')).out;
    const onDevelop = await commit('of develop');
    await git(w.repo, 'update-ref', 'refs/remotes/origin/main', onMain);
    await git(w.repo, 'update-ref', 'refs/remotes/origin/develop', onDevelop);
    await git(w.repo, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/main');
    await commit('of the phase');
    const python = await findPython();
    assert.ok(python, 'python is not installed');
    // what `wave merge` of a closing run adds to its result, by its own function
    const asks = 'import sys; sys.path.insert(0, sys.argv[1]); from apex.execute import integrate; print(integrate.update_base(sys.argv[2], {"project": {"default_branch": "develop"}}))';
    const command = based(w, async () => {
      const ran = await run(python, ['-c', asks, join(APEX, 'lib'), w.repo], { env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
      assert.equal(ran.code, 0, ran.stderr);
      return ran.stdout.trim();
    });
    done(await w.driver({ command }).review(w.job()));
    const from = reviewFrom(w);
    assert.equal(from, onDevelop, `review from = ${from === onMain ? 'the base on main' : from}, want the one on develop`);
  });

  test('read by today’s commands', async () => {
    const w = await world({ waves: [['T1', 'T2', 'T3']] }, { real: true });
    const got = await w.driver().build(w.job());
    done(got);
    const python = await findPython();
    assert.ok(python, 'python is not installed');
    const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1' };
    const head = (await git(w.repo, 'rev-parse', 'HEAD')).out;
    // the evidence row that the real gate leaves in the part's audit log
    const row = 'import sys; sys.path.insert(0, sys.argv[1]); from apex import state; state.append_audit(sys.argv[2], "evidence", sha=sys.argv[3], rc="0", detail=\'{"commands": []}\', cwd=sys.argv[4])';
    const seeded = await run(python, ['-c', row, join(APEX, 'lib'), w.partDirs[0]!, head, w.repo], { env });
    assert.equal(seeded.code, 0, seeded.stderr);
    const ask = async (...words: string[]) => {
      const ran = await run(python, [join(APEX, 'bin', 'apex'), ...words], { cwd: w.repo, env });
      return { ...ran, json: () => JSON.parse(ran.stdout) };
    };
    const listed = (await ask('wave', 'list', '--json')).json().runs[0];
    assert.equal(listed.workers.length, 3, `apex wave list --json names ${listed.workers.length} workers, want 3`);
    assert.deepEqual([listed.state, listed.alive, listed.result.status], ['done', false, 'done']);
    const summary = await ask('wave', '--run', got.run);
    assert.deepEqual([summary.json().gate, summary.json().rounds.split('/')[0]], ['pass', '0'], summary.stdout);
    const cost = await ask('wave', 'cost', '--phase', w.partDirs[0]!, '--json');
    assert.equal(cost.json().workers.roles.executor.looked, 3, cost.stdout + cost.stderr);
    const panel = await ask('panel');
    assert.equal(panel.json().run?.run, got.run, panel.stdout + panel.stderr);
  });
});

test('a finding goes to a fixer and gets a second look', async () => {
  const w = await world({ waves: [['T1']], findings: 1 });
  await thread(w);
  assert.equal(w.steps.count('wave', 'review'), 2);
  assert.equal(w.steps.rounds, 1);
  assert.ok(w.has('fix-1'));
});

test('when the last round is used up the run stops', async () => {
  const w = await world({ waves: [['T1']], findings: 9 });
  done(await w.driver().build(w.job()));
  const got = await w.driver().review(w.job());
  assert.equal(w.steps.count('wave', 'fix'), 4, `fix rounds = ${w.steps.count('wave', 'fix')}, want stopped at 3`);
  assert.equal(got.kind, 'needs-owner', JSON.stringify(got));
  assert.match(got.kind === 'needs-owner' ? got.why : '', /rounds exhausted \(3\/3\)/);
  assert.equal(w.state(got.run).result.status, 'needs-owner');
});

test('rule 52: the reason of an end names no folder of this computer', async () => {
  console.log('rules with a case: 52');
  const w = await world({ waves: [['T1']] });
  const command: ToySteps['command'] = async (words, files) => {
    if (words[1] !== 'merge') return w.steps.command(words, files);
    writeFileSync(files.stdout, JSON.stringify({ ok: false, next: 'owner', why: `no tool in ${w.repo} nor in ${w.repo.replaceAll('\\', '/')}/x` }));
    writeFileSync(files.stderr, '');
    return { pid: 4_000_000, ended: Promise.resolve(1) };
  };
  const got = await w.driver({ command }).build(w.job());
  assert.equal(got.kind, 'needs-owner');
  assert.equal(got.kind === 'needs-owner' && got.why, 'no tool in repo nor in repo/x');
});

test('a change to the shared git setup is not forgotten when the ending of the run fails once', async () => {
  const w = await world({ waves: [['T1']] });
  w.memory!.compare = async () => ['git config core.hookspath changed'];
  const remove = w.memory!.removeWorktree;
  w.memory!.removeWorktree = async () => {
    w.memory!.removeWorktree = remove;
    throw new Cut();
  };
  await assert.rejects(w.driver().build(w.job()), Cut);
  const got = await w.driver().build(w.job());
  assert.equal(got.kind, 'needs-owner', `run whose ending failed once = ${got.kind}, want needs-owner`);
});

test('rule 52: the reason of an end names no folder of a plan that is kept outside the repository', async () => {
  const w = await world({ waves: [['T1']] });
  const partDir = join(w.dir, 'plans', '01-toy');
  mkdirSync(partDir, { recursive: true });
  const command: ToySteps['command'] = async (words, files) => {
    if (words[1] !== 'merge') return w.steps.command(words, files);
    writeFileSync(files.stdout, JSON.stringify({ ok: false, next: 'owner', why: `no plan in ${partDir}` }));
    writeFileSync(files.stderr, '');
    return { pid: 4_000_000, ended: Promise.resolve(1) };
  };
  const got = await w.driver({ command }).build(w.job(partDir));
  assert.equal(got.kind, 'needs-owner');
  assert.equal(got.kind === 'needs-owner' && got.why, 'no plan in 01-toy', `why = ${got.kind === 'needs-owner' && got.why}`);
});

test('a council seat that cannot run is replaced by Claude, and state.json says so', async () => {
  const w = await world({ waves: [['T1']], council: true });
  done(await w.driver().build(w.job()));
  w.orca.fail('orchestration worker-start', { code: 'bad_model', message: 'no such model' });
  const got = await w.driver().review(w.job());
  done(got);
  const state = w.state(got.run);
  assert.equal(state.fallback.model, 'sonnet');
  assert.match(state.fallback.why, /no such model/);
  assert.deepEqual(w.orca.workers.slice(1).map((worker) => [worker.agent, worker.model]), [['claude', 'opus'], ['claude', 'sonnet']]);
});

test('a question goes to the caller, and its answer to the same worker', async () => {
  const w = await world({ waves: [['T1', 'T2']] }, { does: { T1: 'asks' } });
  const got = await w.driver().build(w.job());
  assert.ok(got.kind === 'asking', JSON.stringify(got));
  assert.deepEqual([got.worker, got.question], ['T1/1', 'A or B?']);
  assert.deepEqual([w.state(got.run).state, w.state(got.run).result], ['needs-owner', null]);
  assert.ok(!w.has('T2'), 'merged before the wave was done');
  done(await w.driver().build({ ...w.job(), run: got.run, answer: { worker: got.worker, text: 'B' } }));
  assert.ok(w.has('T1') && w.has('T2'));
  assert.equal(w.state(got.run).qa.T1[0].a, 'B');
});

// controls: with the answer saved after it was sent, `text of the next worker after a lost answer = without the answer, want
// with it`; with it saved at each try, `times the answer is kept = 2, want 1`
test('an answer is kept before it is sent, and once, so a later worker is told it', async () => {
  const w = await world({ waves: [['T1']] }, { does: { T1: 'asks' } });
  const got = await w.driver().build(w.job());
  assert.ok(got.kind === 'asking', JSON.stringify(got));
  const answering = { ...w.job(), run: got.run, answer: { worker: got.worker, text: 'Take the second way.' } };
  // a file where the folder of the messages goes: the driver fails before it sends
  const told = join(w.apex, 'runs', got.run, 'told');
  writeFileSync(told, '');
  await assert.rejects(w.driver().build(answering));
  rmSync(told);
  const lost: Host = { ...w.host, followUp: async () => {
    throw new HostError('down', 'the host went down');
  } };
  await assert.rejects(w.driver({ host: lost }).build(answering), /went down/);
  w.stopping.now = true;
  assert.equal((await w.driver().build({ ...w.job(), run: got.run })).kind, 'stopped');
  w.stopping.now = false;
  done(await w.driver().build({ ...w.job(), run: got.run }));
  const text = readFileSync(w.orca.workers.at(-1)!.brief, 'utf8');
  const seen = text.includes('Take the second way.') ? 'with' : 'without';
  assert.equal(seen, 'with', `text of the next worker after a lost answer = ${seen} the answer, want with it`);
  const kept = w.state(got.run).qa.T1.length;
  assert.equal(kept, 1, `times the answer is kept = ${kept}, want 1`);
});

test('a stop ends the agents and the next driver goes on with new ones', async () => {
  const w = await world({ waves: [['T1']] });
  w.stopping.now = true;
  const got = await w.driver().build(w.job());
  assert.equal(got.kind, 'stopped', JSON.stringify(got));
  assert.ok(w.orca.workers.every((worker) => worker.state !== 'ready'));
  w.stopping.now = false;
  done(await w.driver().build({ ...w.job(), run: got.run }));
  assert.ok(w.has('T1'));
});

test('a part of a phase is one build like any other, and two builds are reviewed once', async () => {
  const w = await world({ waves: [['T1']] }, { parts: ['01-a', '02-b'] });
  done(await w.driver().build({ ...w.job(w.partDirs[0]), thread: false }));
  w.steps.plan = { waves: [['T2']] };
  w.steps.part = w.partDirs[1]!;
  done(await w.driver().build({ ...w.job(w.partDirs[1]), thread: false }));
  assert.ok(w.has('T1') && w.has('T2'));
  done(await w.driver().review({ ...w.job(w.partDirs[1]), thread: false }));
  const reviews = w.steps.count('wave', 'review');
  assert.equal(reviews, 1, `reviews of the two builds = ${reviews}, want 1`);
});

test('a workspace whose creation was cut is removed through the host, like any other', async () => {
  const w = await world({ waves: [['T1']] });
  let cut = true;
  const host: Host = { ...w.host, workspaceCreate: async (wanted) => {
    const made = await w.host.workspaceCreate(wanted);
    if (!cut) return made;
    cut = false;
    throw new Cut();
  } };
  await assert.rejects(w.driver({ host }).build(w.job()), Cut);
  const got = await w.driver({ host }).build(w.job());
  done(got);
  const { kept, removed } = w.state(got.run).result;
  assert.deepEqual([kept.length, removed.length], [0, 1], `workspaces left behind = ${kept.length}, want 0: ${JSON.stringify(kept)}`);
});

test('a workspace that the host refuses to remove is kept with the reason, and the run ends', async () => {
  const w = await world({ waves: [['T1']] });
  const host: Host = { ...w.host, workspaceRemove: async () => {
    throw new HostError('refused', 'the workspace is open');
  } };
  const got = await w.driver({ host }).build(w.job()).catch(() => undefined);
  assert.equal(got?.kind, 'done', `result after a refused removal = ${got?.kind ?? 'none'}, want done`);
  assert.deepEqual(w.state(got!.run).result.kept.map((k: { why: string }) => k.why), ['the workspace is open']);
});

test('a plan that `wave new` refuses ends the thread with the reason, and no answer at all is a fault', async () => {
  const w = await world({ waves: [['T1']] });
  const answers = (code: number | null, text: string): ToySteps['command'] => async (_words, files) => {
    writeFileSync(files.stdout, '');
    writeFileSync(files.stderr, text);
    return { pid: 4_000_000, ended: Promise.resolve(code) };
  };
  let faults = 0;
  let got: Result | undefined;
  while (!got && faults < 3) {
    got = await w.driver({ command: answers(2, `apex wave new: no plan in ${w.partDirs[0]}\n`) }).build(w.job()).catch(() => (faults++, undefined));
  }
  assert.equal(got?.kind, 'needs-owner', `thread with a refused plan = ${got?.kind ?? 'running'} with ${faults} faults, want needs-owner`);
  assert.equal(got?.kind === 'needs-owner' && got.why, 'apex wave new exited 2: apex wave new: no plan in 01-toy');
  await assert.rejects(w.driver({ command: answers(null, '') }).build(w.job()), /apex wave new/);
});

// controls: with exit 77 taken as a refusal, `thread after exit 77 = needs-owner, want tried again`; with the host not asked,
// `calls of wave new with Orca gone = 1, want 0`
test('`wave new` is tried again after a check that ran out of time, and is not asked while Orca is gone', async () => {
  const w = await world({ waves: [['T1']] });
  const late: ToySteps['command'] = async (_words, files) => {
    writeFileSync(files.stdout, '');
    writeFileSync(files.stderr, 'apex wave new: a check of the base ran out of time\n');
    return { pid: 4_000_000, ended: Promise.resolve(77) };
  };
  const got = await w.driver({ command: late }).build(w.job()).catch((error: Error) => error);
  assert.ok(got instanceof Error, `thread after exit 77 = ${'kind' in got && got.kind}, want tried again`);
  assert.match(got.message, /exited 77/);
  const gone: Host = { ...w.host, missing: async () => 'Orca is not running' };
  const waits = await w.driver({ host: gone }).build(w.job()).catch((error: Error) => error);
  assert.equal(w.steps.calls.length, 0, `calls of wave new with Orca gone = ${w.steps.calls.length}, want 0`);
  assert.ok(waits instanceof HostError && waits.kind === 'down', String(waits));
});

// control, with `why` and the output only: `why of a red base = apex wave new exited 3: ..."phase_dir": "x"}, want its reason first`
test('a red base that `wave new` reports ends the thread with its `reason`', async () => {
  const w = await world({ waves: [['T1']] });
  const red: ToySteps['command'] = async (_words, files) => {
    writeFileSync(files.stdout, `tests: 3 failed\n${JSON.stringify({ status: 'needs-owner', reason: 'the base fails its checks', phase_dir: 'x' })}\n`);
    writeFileSync(files.stderr, '');
    return { pid: 4_000_000, ended: Promise.resolve(3) };
  };
  const got = await w.driver({ command: red }).build(w.job());
  const why = got.kind === 'needs-owner' ? got.why : got.kind;
  assert.equal(why, 'apex wave new exited 3: the base fails its checks', `why of a red base = ${why}, want its reason first`);
});

// control, with the limit a fault of the driver: `thread whose step hangs = running with a fault, want needs-owner`
test('a step that does not end within two hours ends the thread for the owner, with its name', async () => {
  const w = await world({ waves: [['T1']] });
  const never: ToySteps['command'] = async (words, files) =>
    words[1] === 'merge' ? { pid: 4_000_000, ended: new Promise<number>(() => {}) } : w.steps.command(words, files);
  const got = await w.driver({ command: never }).build(w.job()).catch(() => undefined);
  assert.equal(got?.kind, 'needs-owner', `thread whose step hangs = ${got?.kind ?? 'running with a fault'}, want needs-owner`);
  assert.match(got?.kind === 'needs-owner' ? got.why : '', /^apex wave merge .*did not end within two hours$/);
});

test('`wave new` hears a stop, and is waited for two hours at most', async () => {
  const w = await world({ waves: [['T1']] });
  w.stopping.now = true;
  assert.equal((await w.driver().build(w.job())).kind, 'stopped');
  assert.equal(w.steps.calls.length, 0, `calls made after a stop was asked = ${w.steps.calls.length}, want 0`);
  w.stopping.now = false;
  const never: ToySteps['command'] = async () => ({ pid: 4_000_000, ended: new Promise<number>(() => {}) });
  const got = await w.driver({ command: never }).build(w.job()).catch(() => undefined);
  assert.equal(got?.kind, 'needs-owner', `thread whose \`wave new\` hangs = ${got?.kind ?? 'running with a fault'}, want needs-owner`);
  assert.match(got?.kind === 'needs-owner' ? got.why : '', /^apex wave new .*did not end within two hours$/);
});

test('a review that was discarded stays discarded after a cut', async () => {
  const w = await world({ waves: [['T1']] }, { does: { r1: 'strays' } });
  done(await w.driver().build(w.job()));
  let cut = true;
  const command: ToySteps['command'] = async (words, files) => {
    if (cut && words[1] === 'findings') {
      cut = false;
      throw new Cut();
    }
    return w.steps.command(words, files);
  };
  await assert.rejects(w.driver({ command }).review(w.job()), Cut);
  done(await w.driver({ command }).review(w.job()));
  const call = w.steps.calls.findLast((words) => words[1] === 'findings')!;
  const given = call.slice(call.indexOf('--report') + 1).join(' ');
  assert.match(given, /-a2/, `reports given to wave findings after a cut = ${/-a2/.test(given) ? 'the second' : 'the discarded one'}, want the second`);
});

/** The toy steps, with the `base` that `wave merge` of a closing run gives in each result that is ok. */
function based(w: World, base: () => Promise<string>): ToySteps['command'] {
  return async (words, files) => {
    const got = await w.steps.command(words, files);
    if (words[1] === 'merge') writeFileSync(files.stdout, JSON.stringify({ ...JSON.parse(readFileSync(files.stdout, 'utf8')), base: await base() }));
    return got;
  };
}

const reviewFrom = (w: World) => {
  const review = w.steps.calls.find((words) => words[1] === 'review')!;
  return review[review.indexOf('--from') + 1];
};

// control, with the note set by a later driver only: `the second seat is told why the first review was discarded = false`
test('the seat that replaces a discarded review is told why, in the same driver', async () => {
  const w = await world({ waves: [['T1']] }, { does: { r1: 'strays' } });
  await thread(w);
  const seats = w.orca.workers.slice(1);
  assert.equal(seats.length, 2, `seats started = ${seats.length}, want 2`);
  const told = readFileSync(seats[1]!.brief, 'utf8').includes('its review was discarded');
  assert.ok(told, `the second seat is told why the first review was discarded = ${told}`);
});

test('a default branch that a resolver brought in moves the start of the review', async () => {
  const w = await world({ waves: [['T1']] });
  done(await w.driver().build(w.job()));
  const start = (await w.memory!.head(w.repo))!;
  const moved = 'b'.repeat(40);
  const brief = join(w.dir, 'resolve-9.md');
  writeFileSync(brief, 'resolve it\n');
  let conflict = true;
  const resolved = based(w, async () => moved);
  const command: ToySteps['command'] = async (words, files) => {
    if (!conflict || !words.includes('--update')) return resolved(words, files);
    conflict = false;
    writeFileSync(files.stdout, JSON.stringify({ ok: false, next: 'resolve', why: 'origin/main conflicts', unit: 'resolve-9', brief, remaining: [] }));
    writeFileSync(files.stderr, '');
    return { pid: 4_000_000, ended: Promise.resolve(1) };
  };
  const got = await w.driver({ command }).review(w.job());
  done(got);
  const from = reviewFrom(w);
  assert.equal(from, moved, `review from = ${from === start ? 'the old base' : from}, want the new merge-base`);
  assert.equal(w.state(got.run).args.base, moved);
});

test('a thread whose pull request is not open any more waits for the owner', async () => {
  const w = await world({ waves: [['T1']] });
  done(await w.driver().build(w.job()));
  w.hub.pulls[0]!.state = 'CLOSED';
  const got = await w.driver().review(w.job());
  assert.equal(got.kind, 'needs-owner', `thread whose pull request was closed = ${got.kind}, want needs-owner`);
  assert.match(got.kind === 'needs-owner' ? got.why : '', /no pull request of apex\/phase is open/);
});

test('a step that is ended from outside is asked again, three times at most', async () => {
  let asked = 0;
  const killed = (w: World, times: number): ToySteps['command'] => async (words, files) => {
    if (!words.includes('--branches') || ++asked > times) return w.steps.command(words, files);
    writeFileSync(files.stdout, '');
    writeFileSync(files.stderr, 'out of memory\n');
    return { pid: 4_000_000, ended: Promise.resolve(null) };
  };
  const once = await world({ waves: [['T1']] });
  const got = await once.driver({ command: killed(once, 1) }).build(once.job());
  assert.equal(got.kind, 'done', `thread after one killed step = ${got.kind}, want done`);
  asked = 0;
  const always = await world({ waves: [['T1']] });
  const ended = await always.driver({ command: killed(always, 9) }).build(always.job());
  assert.equal(ended.kind, 'needs-owner', JSON.stringify(ended));
  assert.match(ended.kind === 'needs-owner' ? ended.why : '', /ended from outside 4 times.*out of memory/);
  assert.equal(asked, 4);
});

// control, with exit code 1 taken as a result's only: `thread after a killed step = failed, want done` (seen on Windows,
// where a killed process ends with 1; elsewhere it ends with no code)
test('a step whose process is killed is asked again', async () => {
  const w = await world({ waves: [['T1']] });
  let kill = true;
  const command: ToySteps['command'] = async (words, files) => {
    if (!kill || !words.includes('--branches')) return w.steps.command(words, files);
    kill = false;
    writeFileSync(files.stdout, '');
    writeFileSync(files.stderr, '');
    // waited for here: the toy's clock would pass two hours before the process is gone. It kills itself; `run` throws for a signal
    const code = await run(process.execPath, ['-e', 'process.kill(process.pid)']).then((ran) => ran.code, () => null);
    return { pid: 4_000_000, ended: Promise.resolve(code) };
  };
  const got = await w.driver({ command }).build(w.job());
  assert.equal(got.kind, 'done', `thread after a killed step = ${got.kind}, want done: ${JSON.stringify(got)}`);
});

test('findings in place of tasks: one fixer, then the checks', async () => {
  const w = await world({ waves: [] });
  const command: ToySteps['command'] = async (words, files) => {
    const got = await w.steps.command(words, files);
    if (words[1] === 'new') {
      const args = JSON.parse(readFileSync(files.stdout, 'utf8'));
      const brief = join(w.dir, 'fix.md');
      writeFileSync(brief, 'fix it\n');
      writeFileSync(files.stdout, JSON.stringify({ ...args, fix: { brief, findings: [{ id: 'F1' }] } }));
    }
    return got;
  };
  done(await w.driver({ command }).build({ ...w.job(), findings: 'findings.json' }));
  assert.deepEqual(w.steps.calls[0]!.slice(-2), ['--fix', 'findings.json']);
  assert.equal(w.orca.workers.length, 1);
  assert.ok(w.has('fix'));
});

// The group `cut`: the driver ends when the n-th thing it asked of the outside is done and before it hears so, and a new one
// goes on. Everything is counted against a run that was not cut.
describe('cut', () => {
  const plan: Plan = { waves: [['T1', 'T2']], red: true, findings: 1 };
  const does = () => ({ T1: 'conflicts', T2: 'conflicts' }) as Does;
  const counts = async (w: World) => ({
    workers: w.orca.workers.length,
    commits: await w.commits(),
    rounds: w.steps.rounds,
    steps: w.steps.calls.filter((call) => call[1] === 'fix').length,
    pulls: w.hub.pulls.length,
  });

  async function cutRun(at: number, parts: string[], threadOf: boolean): Promise<{ w: World; points: number }> {
    const w = await world({ ...plan }, { does: does(), parts, opened: false });
    let points = 0;
    async function through<T>(work: () => Promise<T>): Promise<T> {
      const here = ++points === at;
      const got = await work();
      if (here) throw new Cut();
      return got;
    }
    const command: ToySteps['command'] = (words, files) => through(() => w.steps.command(words, files));
    const host: Host = {
      ...w.host,
      start: (...args) => through(() => w.host.start(...args)).catch((error) => {
        throw error instanceof Cut ? new HostError('down', 'cut') : error;
      }),
    };
    const job = { ...w.job(), thread: threadOf };
    let run: Partial<Record<'build' | 'review', string>> = {};
    for (const entry of ['build', 'review'] as const) {
      for (let tries = 0; ; tries++) {
        assert.ok(tries < 3, `${entry} does not end after a cut at ${at}`);
        try {
          const got = await w.driver({ command, host })[entry]({ ...job, run: run[entry], began: async (id) => void (run[entry] = id) });
          assert.equal(got.kind, 'done', `${entry} cut after ${at}: ${JSON.stringify(got)}`);
          break;
        } catch (error) {
          if (!(error instanceof Cut || (error instanceof HostError && error.message === 'cut'))) throw error;
        }
      }
    }
    return { w, points };
  }

  test('a step that outlives its driver is waited for, not started again', async () => {
    const w = await world({ waves: [['T1']] });
    let atWork = 0;
    let most = 0;
    let cut = true;
    let goOn: (() => Promise<void>) | undefined;
    const command: ToySteps['command'] = async (words, files) => {
      if (!words.includes('--branches')) return w.steps.command(words, files);
      most = Math.max(most, ++atWork);
      if (!cut) {
        const got = await w.steps.command(words, files);
        atWork--;
        return got;
      }
      cut = false;
      // the step holds its lock and works on without the driver, and ends a few looks of the next one later
      const lock = files.lock ? await hold(files.lock, 0) : undefined;
      let looks = 30;
      goOn = async () => {
        if (--looks) return;
        goOn = undefined;
        await w.steps.command(words, files);
        atWork--;
        lock?.close();
      };
      throw new Cut();
    };
    await assert.rejects(w.driver({ command }).build(w.job()), Cut);
    const got = await w.driver({ command, meanwhile: async () => goOn?.() }).build(w.job());
    assert.equal(most, 1, `steps at work at once = ${most}, want 1`);
    done(got);
  });

  for (const [name, parts, threadOf] of [['a thread', ['01-toy'], true], ['a part of a phase', ['01-a'], false]] as const) {
    test(`${name}: a cut at each step and each start changes no count`, async () => {
      const whole = await cutRun(0, [...parts], threadOf);
      const want = await counts(whole.w);
      assert.ok(whole.points > 10, `only ${whole.points} points to cut at`);
      assert.equal(want.pulls, 1, `pull requests of a run that was not cut = ${want.pulls}, want 1`);
      const cuts = Array.from({ length: whole.points }, (_, i) => i + 1);
      const named = { workers: 'workers started', commits: 'commits', rounds: 'rounds used after the cut', steps: 'calls of wave fix', pulls: 'pull requests' };
      const wrong: string[] = [];
      // side by side: each has a world of its own
      await Promise.all(Array.from({ length: availableParallelism() }, async () => {
        for (let at = cuts.pop(); at; at = cuts.pop()) {
          const got = await counts((await cutRun(at, [...parts], threadOf)).w);
          for (const [key, label] of Object.entries(named) as [keyof typeof named, string][]) {
            if (got[key] !== want[key]) wrong.push(`cut after ${at}: ${label} = ${got[key]}, want ${want[key]}`);
          }
        }
      }));
      assert.deepEqual(wrong, [], wrong.join('; '));
      console.log(`cut: ${name}, ${whole.points} points`);
    });
  }
});
