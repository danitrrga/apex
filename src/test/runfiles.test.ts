// The run files of the new loop are the ones today's commands read. Python is asked: `apex wave list`, and config.apex_dir.
//
// Control, with the lock of the branch not taken: apex wave list = dead, want alive
// Control, with `fallback` left out of a new run: keys not written: fallback
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { test, type TestContext } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { newWorker, openRun, readSteps } from '../build/runfiles.ts';
import { apexFolder } from '../core/apex-folder.ts';
import { isAlive, startApart } from '../system/processes.ts';
import { findPython, run } from '../system/programs.ts';

const APEX = resolve(import.meta.dirname, '../..');

// The keys of a finished `apex wave run` of the Python loop on the toy Orca of tests/wave_run_world.py, and `fallback`, which
// Run.fall_back adds when the council seat cannot run.
const PYTHON = {
  run: [
    'announced', 'args', 'branch', 'events', 'fallback', 'flags', 'forwarded', 'orca_run', 'part_dir', 'pid', 'repo_added',
    'result', 'run', 'started', 'state', 'step', 'steps', 'terminal', 'terminal_made', 'wave_ci', 'workers', 'worktrees',
  ],
  worker: [
    'agent', 'ask_since', 'asked_idle', 'asking', 'attempt', 'dispatch', 'idle_since', 'line', 'model', 'released', 'report',
    'role', 'settled_since', 'started', 'state', 'unit', 'worktree',
  ],
};

interface Toy {
  dir: string;
  env: NodeJS.ProcessEnv;
  /** closed before the folder is removed: Windows removes no open file */
  open: { close(): void }[];
}

// neither the real home nor the real configuration, for git and for Python
function toy(t: TestContext): Toy {
  const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-runfiles-')));
  const open: Toy['open'] = [];
  t.after(() => {
    for (const files of open) files.close();
    rmSync(dir, { recursive: true, force: true, maxRetries: 10 });
  });
  writeFileSync(join(dir, 'gitconfig'), '');
  const env = { ...process.env, HOME: dir, USERPROFILE: dir, CLAUDE_CONFIG_DIR: dir, GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1' };
  // apexFolder runs git in this process
  Object.assign(process.env, { GIT_CONFIG_GLOBAL: env.GIT_CONFIG_GLOBAL, GIT_CONFIG_NOSYSTEM: '1' });
  return { dir, env, open };
}

async function git(world: Toy, cwd: string, ...args: string[]): Promise<void> {
  const ran = await run('git', ['-C', cwd, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args], { env: world.env });
  assert.equal(ran.code, 0, ran.stderr);
}

async function repository(world: Toy, name: string): Promise<string> {
  const top = join(world.dir, name);
  mkdirSync(top, { recursive: true });
  await git(world, top, 'init', '-q', '-b', 'main');
  await git(world, top, 'commit', '-q', '--allow-empty', '-m', 'first');
  return top;
}

async function python(): Promise<string> {
  const found = await findPython();
  assert.ok(found, 'python is not installed');
  return found;
}

async function listed(world: Toy, top: string) {
  const ran = await run(await python(), [join(APEX, 'bin', 'apex'), 'wave', 'list', '--json'], { cwd: top, env: world.env });
  assert.equal(ran.code, 0, ran.stderr);
  return (JSON.parse(ran.stdout) as { runs: Record<string, unknown>[] }).runs;
}

const FIRST = { run: '01-alpha-abc1234-1', branch: 'apex/phase', part_dir: '/x/.apex/milestones/v1/phases/01-alpha', args: { waves: [{ n: 1, tasks: [{ id: 'T1' }] }], done: [] }, flags: {} };

test('a run written here has every key of a run of Python', async (t) => {
  const world = toy(t);
  const top = await repository(world, 'app');
  const files = await openRun((await apexFolder(top)).apex, FIRST);
  world.open.push(files);
  files.state.workers['T1/1'] = newWorker({ unit: 'T1', role: 'executor', worktree: top, attempt: 1 });
  await files.save();
  const written = JSON.parse(readFileSync(join(files.folder, 'state.json'), 'utf8'));
  const missing = [
    ...PYTHON.run.filter((key) => !(key in written)),
    ...PYTHON.worker.filter((key) => !(key in written.workers['T1/1'])),
  ];
  assert.deepEqual(missing, [], `keys not written: ${missing.join(', ')}`);
});

test('row 44: a run is listed as alive while its writer lives, and as dead after it was killed', async (t) => {
  const world = toy(t);
  const top = await repository(world, 'app');
  const ready = join(world.dir, 'ready');
  const writer = join(world.dir, 'writer.mjs');
  const url = (path: string) => JSON.stringify(pathToFileURL(join(import.meta.dirname, path)).href);
  writeFileSync(
    writer,
    `import { writeFileSync } from 'node:fs';
import { openRun } from ${url('../build/runfiles.ts')};
import { apexFolder } from ${url('../core/apex-folder.ts')};
const files = await openRun((await apexFolder(${JSON.stringify(top)})).apex, ${JSON.stringify(FIRST)});
writeFileSync(${JSON.stringify(ready)}, '');
setTimeout(() => files.close(), 60000);
`,
  );
  const pid = await startApart(process.execPath, [writer], { env: world.env });
  t.after(() => isAlive(pid) && process.kill(pid, 'SIGKILL'));
  for (let n = 0; !existsSync(ready); n++) {
    assert.ok(n < 2000 && isAlive(pid), 'the writer did not write its run');
    await pause(10);
  }
  const [row] = await listed(world, top);
  assert.equal(row!.alive, true, `apex wave list = ${row!.alive ? 'alive' : 'dead'}, want alive`);
  assert.equal(row!.run, FIRST.run);
  assert.equal(row!.part, '01-alpha');
  await assert.rejects(openRun((await apexFolder(top)).apex, { ...FIRST, run: 'other' }), /apex\/phase/, 'one live run for a branch');

  process.kill(pid, 'SIGKILL');
  for (let n = 0; isAlive(pid); n++) {
    assert.ok(n < 2000, 'the writer did not end');
    await pause(10);
  }
  assert.equal((await listed(world, top))[0]!.alive, false);
});

test('a run that waits for somebody is needs-owner, and active again when it is opened again', async (t) => {
  const world = toy(t);
  const top = await repository(world, 'app');
  const { apex } = await apexFolder(top);
  const first = await openRun(apex, FIRST);
  world.open.push(first);
  first.state.state = 'needs-owner';
  first.note('waits  for\nan answer');
  for (let n = 0; n < 20; n++) first.note(`line ${n} ${'x'.repeat(300)}`);
  await first.save();
  first.close();
  const [waiting] = await listed(world, top);
  assert.deepEqual([waiting!.state, waiting!.alive, waiting!.result], ['needs-owner', false, null]);
  const events = waiting!.events as string[];
  assert.equal(events.length, 8);
  assert.ok(events.every((line) => line.length <= 200));

  const again = await openRun(apex, FIRST);
  world.open.push(again);
  assert.equal(again.state.state, 'active');
  assert.equal(again.state.started, first.state.started);
  again.state.state = 'done';
  again.state.result = { status: 'done', why: 'w', kept: [], removed: [], leftover: [] };
  await again.save();
  again.close();
  const ended = await openRun(apex, FIRST);
  world.open.push(ended);
  assert.equal(ended.state.state, 'done', 'an ended run stays ended');
});

test('the step files are read in the order of their numbers, and one that cannot be read is left out', async (t) => {
  const { dir } = toy(t);
  for (const [name, text] of [['10-review.json', '{"step":"review"}'], ['2-integrate.json', '{"step":"integrate"}'], ['3-findings.json', '{'], ['state.json', '{}']]) {
    writeFileSync(join(dir, name!), text!);
  }
  assert.deepEqual(await readSteps(dir), [{ step: 'integrate' }, { step: 'review' }]);
  assert.deepEqual(await readSteps(join(dir, 'none')), []);
});

test("apex's folder is the one of config.apex_dir, from a worktree and from a repository that a workspace declares", async (t) => {
  const world = toy(t);
  const workspace = await repository(world, 'ws');
  const nested = await repository(world, 'ws/code');
  const plain = await repository(world, 'plain');
  await git(world, plain, 'worktree', 'add', '-q', '-b', 'side', join(world.dir, 'side'));
  mkdirSync(join(workspace, '.claude'));
  writeFileSync(join(workspace, '.claude', 'apex.json'), JSON.stringify({ project: { repos: { code: { path: 'code' } } } }));
  const places = [workspace, nested, plain, join(world.dir, 'side')];
  for (const cwd of places) {
    const code = 'import sys; sys.path.insert(0, sys.argv[1]); from apex import config; print(config.apex_dir(sys.argv[2]))';
    const ran = await run(await python(), ['-c', code, join(APEX, 'lib'), cwd], { env: world.env });
    assert.equal(ran.code, 0, ran.stderr);
    assert.equal((await apexFolder(cwd)).apex, resolve(ran.stdout.trim()), cwd);
  }
  assert.equal((await apexFolder(nested)).git, join(nested, '.git'), 'the common git folder is its own repository’s');
  assert.equal((await apexFolder(join(world.dir, 'side'))).git, join(plain, '.git'));
  // a .git that leads nowhere, so that no repository around the temporary folder is found instead
  const none = join(world.dir, 'none');
  mkdirSync(none);
  writeFileSync(join(none, '.git'), 'gitdir: gone\n');
  await assert.rejects(apexFolder(none), /git repository/);
});
