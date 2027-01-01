// A worker's place: made, prepared and removed without losing work, and the shared git setup that no worker may change. By the
// numbers of the table "Rules learnt about Orca and Windows" (research/ts-1). Git is real, since git is the point. A rule
// without a case is a failure.
//
// Controls, each seen red with the rule broken in src/build/:
//   the removal forced (`branch -D`, no look at what is merged): `the commit only this branch had is gone`
//   no exclude line: `git status in the worktree = ?? .claude/settings.local.json, want empty`
//   the settings of a thread's agent left out: `GH_TOKEN in its workspace = unset, want none`
//   the shared git setup not compared: `changes told = 0, want core.hooksPath`
import assert from 'node:assert/strict';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { compare, snapshot, stray } from '../build/guard.ts';
import type { WorktreeRecord } from '../build/runfiles.ts';
import { makeWorktree, prepareWorktree, removeWorktree } from '../build/worktrees.ts';
import { HostError, type Host, type NewWorkspace } from '../orca/host.ts';
import { run } from '../system/programs.ts';

const OWED = [33, 34, 35, 36, 37, 38, 39, 47];

async function git(cwd: string, ...args: string[]): Promise<string> {
  const ran = await run('git', ['-C', cwd, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args]);
  assert.equal(ran.code, 0, ran.stderr);
  return ran.stdout.trim();
}

const succeeds = async (cwd: string, ...args: string[]) => (await run('git', ['-C', cwd, ...args])).code === 0;

/** A repository with one commit, in a folder that is also the home of every git the test starts. */
async function world(t: TestContext) {
  const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-worktrees-')));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  writeFileSync(join(dir, 'gitconfig'), '');
  // neither the real home nor the real configuration
  Object.assign(process.env, { HOME: dir, USERPROFILE: dir, XDG_CONFIG_HOME: dir, GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1' });
  const repo = join(dir, 'repo');
  mkdirSync(repo);
  await git(repo, 'init', '-q', '-b', 'main');
  writeFileSync(join(repo, 'a.txt'), 'a\n');
  await git(repo, 'add', 'a.txt');
  await git(repo, 'commit', '-q', '-m', 'first');
  const head = await git(repo, 'rev-parse', 'HEAD');
  return { dir, repo, head };
}

/** The part of a host that makes and removes workspaces, on real git, and as Orca does it: `-2` for a taken name, never force. */
function gitHost(dir: string) {
  const asked: NewWorkspace[] = [];
  const removed: string[] = [];
  const faults: { at?: string; remove?: HostError } = {};
  const host: Pick<Host, 'workspaceCreate' | 'workspaceRemove'> = {
    async workspaceCreate(wanted) {
      asked.push(wanted);
      if (!statSync(join(wanted.repo, '.git')).isDirectory()) throw new HostError('refused', 'repo_not_found');
      let name = wanted.name;
      for (let n = 2; existsSync(join(dir, 'ws', name)); n++) name = `${wanted.name}-${n}`;
      const branch = name === wanted.name ? wanted.branch! : `${wanted.branch}${name.slice(wanted.name.length)}`;
      const path = join(dir, 'ws', name);
      await git(wanted.repo, 'worktree', 'add', '-q', '-b', branch, path, faults.at ?? wanted.base);
      return { id: path, path, branch: `refs/heads/${branch}`, head: await git(path, 'rev-parse', 'HEAD') };
    },
    async workspaceRemove(id) {
      removed.push(id);
      if (faults.remove) throw faults.remove;
      const repo = asked[0]!.repo;
      const branch = await git(id, 'rev-parse', '--abbrev-ref', 'HEAD');
      const ran = await run('git', ['-C', repo, 'worktree', 'remove', id]);
      if (ran.code !== 0) throw new HostError('refused', ran.stderr);
      return { branchDeleted: await succeeds(repo, 'branch', '-d', branch) };
    },
  };
  return { host, asked, removed, faults };
}

async function made(t: TestContext) {
  const at = await world(t);
  const orca = gitHost(at.dir);
  const records: WorktreeRecord[] = [];
  const saved: string[] = [];
  const save = async () => void saved.push(JSON.stringify(records));
  const make = (more: Partial<Parameters<typeof makeWorktree>[3]> = {}) =>
    makeWorktree(orca.host, records, save, {
      repoCheckout: at.repo, name: 'T1', base: at.head, branch: 'apex-wt/T1', role: 'executor', unit: 'T1', attempt: 1, comment: 'c', ...more,
    });
  return { ...at, ...orca, records, saved, make };
}

const CASES: [rules: number[], name: string, check: (t: TestContext) => Promise<void>][] = [
  [[33], 'path and branch are what the host answered, not what was asked', async (t) => {
    const { dir, make, records, saved } = await made(t);
    await make();
    const second = await make();
    assert.equal(second.path, join(dir, 'ws', 'T1-2'));
    assert.equal(second.branch, 'apex-wt/T1-2');
    assert.equal(records.length, 2);
    // written down before the host was asked, so that a cut leaves a trace
    assert.equal(JSON.parse(saved[0]!)[0].path, null);
    assert.equal(JSON.parse(saved.at(-1)!)[1].path, second.path);
  }],
  [[33], 'from a thread, whose checkout is a worktree itself, the host is told the main folder', async (t) => {
    const { repo, make, asked } = await made(t);
    const thread = await make();
    // Seen red with the thread's own folder: repo_not_found
    await make({ repoCheckout: thread.path!, name: 'T2', branch: 'apex-wt/T2' });
    assert.deepEqual(asked.map((wanted) => wanted.repo), [repo, repo]);
  }],
  [[34], 'a worktree that is not at the asked commit is removed', async (t) => {
    const { repo, make, records, faults, removed } = await made(t);
    const base = await git(repo, 'rev-parse', 'HEAD');
    await git(repo, 'commit', '-q', '--allow-empty', '-m', 'second');
    faults.at = 'HEAD';
    await assert.rejects(make({ base }), /removed/);
    assert.equal(removed.length, 1);
    assert.deepEqual(records, []);
    await assert.rejects(make({ base: 'f'.repeat(40) }), /is not a commit/);
    assert.equal(removed.length, 1);
  }],
  [[34], 'a removal that is not answered keeps the record and pauses', async (t) => {
    const { repo, make, records, faults } = await made(t);
    const base = await git(repo, 'rev-parse', 'HEAD');
    await git(repo, 'commit', '-q', '--allow-empty', '-m', 'second');
    Object.assign(faults, { at: 'HEAD', remove: new HostError('unsure', 'timed out') });
    await assert.rejects(make({ base, branch: 'apex-wt/T2', name: 'T2' }), (error) => error instanceof HostError && error.kind === 'unsure');
    assert.equal(records.length, 1);
  }],
  [[36], 'the workspace is asked at the commit, under the parent that the caller names', async (t) => {
    const { repo, head, make, asked } = await made(t);
    await make({ base: head.slice(0, 8), parent: repo });
    assert.deepEqual(asked[0], { repo, name: 'T1', base: head, branch: 'apex-wt/T1', parent: repo, comment: 'c' });
  }],
  [[35], 'a clean and merged worktree is removed with its branch', async (t) => {
    const { repo, make, host } = await made(t);
    const record = await make();
    writeFileSync(join(record.path!, 'b.txt'), 'b\n');
    await git(record.path!, 'add', 'b.txt');
    await git(record.path!, 'commit', '-q', '-m', 'work');
    await git(repo, 'merge', '-q', '--no-ff', '-m', 'merged', record.branch!);
    assert.deepEqual(await removeWorktree(host, record, repo), { removed: true, notes: [] });
    assert.ok(!existsSync(record.path!));
    assert.ok(!(await succeeds(repo, 'show-ref', '--verify', '--quiet', `refs/heads/${record.branch}`)), 'the branch stayed');
  }],
  [[35], 'work that is not merged, or not committed, keeps the worktree', async (t) => {
    const { repo, make, host, removed } = await made(t);
    const committed = await make();
    await git(committed.path!, 'commit', '-q', '--allow-empty', '-m', 'work');
    const sha = await git(committed.path!, 'rev-parse', 'HEAD');
    const first = await removeWorktree(host, committed, repo);
    assert.ok(await git(repo, 'branch', '--contains', sha), 'the commit only this branch had is gone');
    assert.equal(first.removed, false);
    assert.match(first.notes.join(), /not merged/);

    const dirty = await make({ name: 'T2', branch: 'apex-wt/T2' });
    writeFileSync(join(dirty.path!, 'new.txt'), 'n\n');
    const second = await removeWorktree(host, dirty, repo);
    assert.ok(existsSync(join(dirty.path!, 'new.txt')), 'the file that was not committed is gone');
    assert.match(second.notes.join(), /not clean/);
    assert.deepEqual(removed, []);
  }],
  [[35], 'a path that is gone leaves only its branch, which stays when it is not merged', async (t) => {
    const { repo, make, host } = await made(t);
    const record = await make();
    await git(record.path!, 'commit', '-q', '--allow-empty', '-m', 'work');
    const sha = await git(record.path!, 'rev-parse', 'HEAD');
    await git(repo, 'worktree', 'remove', record.path!);
    const got = await removeWorktree(host, record, repo);
    assert.ok(await git(repo, 'branch', '--contains', sha), 'the commit only this branch had is gone');
    assert.equal(got.removed, true);
    assert.match(got.notes.join(), /apex-wt\/T1 kept/);
  }],
  [[37, 39], 'the settings are a private copy with the cache switch, without the unused tools, and git sees none of it', async (t) => {
    const { repo, make } = await made(t);
    const source = { env: { TOKEN: 'fake-secret' }, model: 'opus', permissions: { allow: ['Bash(ls *)'], deny: ['Bash(rm *)', 'Workflow'] } };
    mkdirSync(join(repo, '.claude'));
    writeFileSync(join(repo, '.claude', 'settings.local.json'), JSON.stringify(source));
    const worktree = (await make()).path!;
    const where = { mainCheckout: repo, worktree, role: 'executor', run: 'run-1', unit: 'T1', thread: false };
    await prepareWorktree(where);
    await prepareWorktree(where);
    const status = await git(worktree, 'status', '--porcelain', '-uall');
    assert.equal(status, '', `git status in the worktree = ${status}, want empty`);
    const got = JSON.parse(readFileSync(join(worktree, '.claude', 'settings.local.json'), 'utf8'));
    assert.deepEqual(got.env, { TOKEN: 'fake-secret', FORCE_PROMPT_CACHING_5M: '1' });
    assert.deepEqual(got.permissions.allow, ['Bash(ls *)']);
    assert.deepEqual([...got.permissions.deny].sort(),
      ['Agent', 'AskUserQuestion', 'Bash(rm *)', 'ListAgents', 'ReportFindings', 'ScheduleWakeup', 'ShareOnboardingGuide', 'Workflow']);
    assert.equal(got.disableBundledSkills, true);
    assert.equal(got.model, 'opus');
    assert.ok(!('enabledPlugins' in got) && !('allowedMcpServers' in got), 'an executor keeps its plugins and servers');
    const gitDir = await git(worktree, 'rev-parse', '--absolute-git-dir');
    assert.deepEqual(JSON.parse(readFileSync(join(gitDir, 'apex-worker.json'), 'utf8')), { role: 'executor', run: 'run-1', unit: 'T1' });
    const exclude = readFileSync(join(repo, '.git', 'info', 'exclude'), 'utf8').split('\n');
    assert.equal(exclude.filter((line) => line === '.claude/settings.local.json').length, 1);
    if (process.platform !== 'win32') {
      assert.equal(statSync(join(worktree, '.claude', 'settings.local.json')).mode & 0o777, 0o600);
    }
  }],
  [[38], 'a reading role has no other plugin, no MCP server and no global skill', async (t) => {
    const { dir, repo, make } = await made(t);
    const home = join(dir, 'claude');
    for (const name of ['alpha', 'beta', '.hidden']) {
      mkdirSync(join(home, 'skills', name), { recursive: true });
      writeFileSync(join(home, 'skills', name, 'SKILL.md'), 'x');
    }
    mkdirSync(join(home, 'skills', 'synced'));
    writeFileSync(join(home, 'settings.json'), JSON.stringify({ enabledPlugins: { 'global@shop': true, 'apex@apex': true } }));
    mkdirSync(join(repo, '.claude'));
    writeFileSync(join(repo, '.claude', 'settings.local.json'),
      JSON.stringify({ enabledPlugins: { 'ponytail@ponytail': true, 'design@shop': true }, skillOverrides: { gamma: 'off' } }));
    const worktree = (await make()).path!;
    await prepareWorktree({ mainCheckout: repo, worktree, role: 'reviewer', run: 'run-1', unit: 'r1', thread: false, claudeHome: home });
    const got = JSON.parse(readFileSync(join(worktree, '.claude', 'settings.local.json'), 'utf8'));
    assert.deepEqual(got.enabledPlugins, { 'global@shop': false, 'apex@apex': true, 'ponytail@ponytail': true, 'design@shop': false });
    assert.deepEqual(got.allowedMcpServers, []);
    assert.deepEqual(got.skillOverrides, { gamma: 'off', alpha: 'off', beta: 'off' });
  }],
  [[39], 'the settings are never written through a link', async (t) => {
    const { dir, repo, make } = await made(t);
    const worktree = (await make()).path!;
    const elsewhere = join(dir, 'elsewhere');
    mkdirSync(elsewhere);
    // a junction needs no right of its own on Windows, and is a plain link elsewhere
    symlinkSync(elsewhere, join(worktree, '.claude'), 'junction');
    await assert.rejects(prepareWorktree({ mainCheckout: repo, worktree, role: 'executor', run: 'r', unit: 'T1', thread: false }), /NOT written/);
    assert.deepEqual(readdirSync(elsewhere), []);
  }],
  [[37], "a thread's agent is prepared without the owner's GitHub login", async (t) => {
    const { repo, make } = await made(t);
    mkdirSync(join(repo, '.claude'));
    writeFileSync(join(repo, '.claude', 'settings.local.json'), JSON.stringify({ env: { TOKEN: 'kept' } }));
    const worktree = (await make()).path!;
    await prepareWorktree({ mainCheckout: repo, worktree, role: 'executor', run: 'r', unit: 'T1', thread: true });
    const { env } = JSON.parse(readFileSync(join(worktree, '.claude', 'settings.local.json'), 'utf8'));
    assert.equal(env.GH_TOKEN, 'none', `GH_TOKEN in its workspace = ${env.GH_TOKEN ?? 'unset'}, want none`);
    assert.deepEqual(readdirSync(env.GH_CONFIG_DIR), []);
    const { GH_CONFIG_DIR, ...rest } = env;
    assert.deepEqual(rest, {
      TOKEN: 'kept', FORCE_PROMPT_CACHING_5M: '1', GH_TOKEN: 'none', GIT_TERMINAL_PROMPT: '0', GCM_INTERACTIVE: 'never',
      GIT_CONFIG_COUNT: '1', GIT_CONFIG_KEY_0: 'credential.helper', GIT_CONFIG_VALUE_0: '', GIT_SSH_COMMAND: 'false',
    });
    // git itself: with a helper that would answer, these settings leave it without one
    await git(repo, 'config', 'credential.helper', '!f() { echo username=u; echo password=p; }; f');
    const fill = await run('git', ['-C', worktree, 'credential', 'fill'], { env: { ...process.env, ...env }, input: 'protocol=https\nhost=example.com\n\n' });
    assert.notEqual(fill.code, 0, 'git still found a login');
    // a login that the settings bring themselves goes too
    writeFileSync(join(repo, '.claude', 'settings.local.json'), JSON.stringify({ env: { GH_TOKEN: 'the-owners' } }));
    await prepareWorktree({ mainCheckout: repo, worktree, role: 'executor', run: 'r', unit: 'T1', thread: true });
    assert.equal(JSON.parse(readFileSync(join(worktree, '.claude', 'settings.local.json'), 'utf8')).env.GH_TOKEN, 'none');
  }],
  [[47], 'what a reading seat left behind: a moved HEAD and a changed file, not a mode alone', async (t) => {
    const { repo } = await world(t);
    await git(repo, 'config', 'core.filemode', 'true');
    await git(repo, 'update-index', '--chmod=+x', 'a.txt');
    await git(repo, 'commit', '-q', '-m', 'executable');
    chmodSync(join(repo, 'a.txt'), 0o644);
    const head = await git(repo, 'rev-parse', 'HEAD');
    assert.deepEqual(await stray(repo, head), []);
    writeFileSync(join(repo, 'new.txt'), 'n\n');
    assert.deepEqual(await stray(repo, head), []);
    assert.deepEqual(await stray(repo, head, true), ['new.txt']);
    writeFileSync(join(repo, 'a.txt'), 'changed\n');
    assert.deepEqual(await stray(repo, head), ['a.txt']);
    await git(repo, 'commit', '-q', '-am', 'moved');
    assert.match((await stray(repo, head)).join(), /^HEAD moved from/);
  }],
  [[], 'a worker that changed the shared git setup is told', async (t) => {
    const { repo } = await world(t);
    await git(repo, 'branch', 'phase');
    const snap = async () => snapshot(repo, 'refs/heads/phase', ['refs/heads/main', 'refs/heads/none']);
    const before = await snap();
    await git(repo, 'config', 'core.hooksPath', 'elsewhere');
    const hooksPath = await compare(repo, before);
    assert.ok(hooksPath.includes('git config core.hookspath changed'), `changes told = ${hooksPath.length}, want core.hooksPath`);
    assert.ok(hooksPath.some((line) => line.startsWith('the hooks path changed to ')), hooksPath.join());
    await git(repo, 'config', '--unset', 'core.hooksPath');

    const hooked = await snap();
    mkdirSync(join(repo, '.git', 'hooks'), { recursive: true });
    writeFileSync(join(repo, '.git', 'hooks', 'pre-push'), 'x');
    assert.match((await compare(repo, hooked)).join(), /^hook file .*pre-push added$/);

    const moved = await snap();
    await git(repo, 'commit', '-q', '--allow-empty', '-m', 'on main');
    await git(repo, 'update-ref', 'refs/heads/phase', 'HEAD');
    // main went forward, which is no worker's doing; the phase branch may not move at all
    assert.match((await compare(repo, moved)).join(), /^the phase ref refs\/heads\/phase moved from/);

    const rewritten = await snap();
    await git(repo, 'commit', '-q', '--amend', '--allow-empty', '-m', 'rewritten');
    assert.match((await compare(repo, rewritten)).join(), /^the default ref refs\/heads\/main was rewritten/);
  }],
  [[], 'the lines that Orca and a push write are not a change', async (t) => {
    const { repo } = await world(t);
    await git(repo, 'branch', 'phase');
    await git(repo, 'remote', 'add', 'origin', join(repo, '..', 'origin'));
    const before = await snapshot(repo, 'refs/heads/phase', ['refs/heads/main']);
    await git(repo, 'branch', 'side');
    await git(repo, 'config', 'branch.side.base', 'main');
    await git(repo, 'config', 'branch.side.remote', 'origin');
    await git(repo, 'config', 'branch.side.merge', 'refs/heads/side');
    assert.deepEqual(await compare(repo, before), []);
    await git(repo, 'config', 'branch.side.remote', 'elsewhere');
    await git(repo, 'config', 'branch.phase.remote', 'origin');
    assert.deepEqual(await compare(repo, before), ['git config branch.phase.remote changed', 'git config branch.side.remote changed']);
  }],
];

for (const [rules, name, check] of CASES) test(`${rules.length ? `rows ${rules.join(', ')}: ` : ''}${name}`, check);

test('each rule that a worktree owes has a case', () => {
  const have = [...new Set(CASES.flatMap(([rules]) => rules))].sort((a, b) => a - b);
  console.log(`rules with a case: ${have.join(' ')}`);
  assert.deepEqual(have, OWED);
});
