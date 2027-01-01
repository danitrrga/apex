// The live script against the toys: the toy Orca, the toy steps and a `gh` in memory that clones a real local repository.
// Both threads are led in this process, by the daemon's own round and the real driver. The threads' git is the one in memory:
// only what the script itself does with its clone is git's.
//
// Controls, each seen red with the rule broken in src/live/hand-plan.ts:
//   the check for an agent that chose left out: `script with an agent that chose = exit 0, want 1`
//   the removal only at the good end: `repositories left = 1, want 0`
//   the terminals not looked at: `script with a tab of its own in a workspace = exit 0, want 1`
//   a look at the terminals while Orca is down: `FAIL: not within 30 minutes: Orca gone`
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { apexFolder } from '../core/apex-folder.ts';
import { round, type Started } from '../daemon/daemon.ts';
import { drive, type DriverTools } from '../daemon/driver.ts';
import { takeRequests } from '../daemon/requests.ts';
import { daemonHome, planFolder, readThread } from '../daemon/store.ts';
import { github, type Gh } from '../github/github.ts';
import { handPlan, type World } from '../live/hand-plan.ts';
import type { Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import type { Output } from '../system/programs.ts';
import { turn, unitOf, type Does } from './toys/agent.ts';
import { MemoryGit } from './toys/git.ts';
import { ToyGitHub } from './toys/github.ts';
import { ToyOrca, type ToyWorker } from './toys/orca.ts';
import { git, ToySteps, withWorktrees } from './toys/steps.ts';

const made: string[] = [];
after(() => made.forEach((path) => rmSync(path, { recursive: true, force: true, maxRetries: 10 })));

interface Options {
  /** the builder of the open choice takes one side by itself and never asks */
  decides?: boolean;
  /** it asks inside Orca, is told that nobody coordinates and reports done; sent back, it asks as it should */
  told?: boolean;
  /** a terminal that is no agent's, in the workspace of a builder */
  tab?: boolean;
  /** the checks of the pull request are red */
  red?: boolean;
}

const ALONE = 'No one coordinates Run run_1 now, so no one will read your question. Decide it yourself and say what you chose when you report.';

function toys(options: Options = {}) {
  const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-hand-')));
  made.push(dir);
  writeFileSync(join(dir, 'gitconfig'), '');
  Object.assign(process.env, {
    HOME: dir, USERPROFILE: dir, CLAUDE_CONFIG_DIR: dir, GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1',
    GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.com', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.com',
  });
  const orca = new ToyOrca();
  const plain = orcaHost({ run: orca.run, now: orca.now, sleep: orca.sleep, home: '/toy/home', env: {} });
  const removed: string[] = [];
  const memory = new MemoryGit();
  /** the host of the drivers: its workspaces are the ones in memory */
  const threadTrees = memory.host(plain, join(dir, 'threads'));
  const host: Host = {
    ...plain,
    // the script's own trial has workspaces that git makes, from whichever clone asks
    // as the real host does, it makes the repository a project of Orca first
    workspaceCreate: (wanted) => {
      if (!orca.repos.includes(wanted.repo)) orca.repos.push(wanted.repo);
      return withWorktrees(plain, wanted.repo, join(dir, 'trees')).workspaceCreate(wanted);
    },
    async workspaceRemove(id) {
      removed.push(id);
      if (id.startsWith(join(dir, 'threads'))) return threadTrees.workspaceRemove(id);
      // not from inside the folder that goes: Windows would keep it
      const { git: common } = await apexFolder(id);
      if ((await git(dirname(common), 'worktree', 'remove', id)).code) throw new Error(`no removal of ${id}`);
      return { branchDeleted: false };
    },
  };

  const hub = new ToyGitHub();
  const repositories = new Set<string>();
  const ok = (stdout = ''): Output => ({ code: 0, stdout, stderr: '' });
  /** the forms of `gh` 2.106.0 that the script and the driver use, and no other */
  const gh: Gh = async (args, cwd) => {
    const words = args.join(' ');
    if (words === 'api user --jq .login') return ok('toy-account\n');
    const [group, verb, name] = args;
    if (group === 'api' && verb === 'user/repos' && words.endsWith(' -F private=true -F auto_init=true')) {
      const made = `toy-account/${args[3]!.replace('name=', '')}`;
      repositories.add(made);
      return ok(JSON.stringify({ id: 4711, full_name: made, private: true }));
    }
    if (group === 'api' && args.length === 2 && repositories.has(verb!.replace(/^repos\//, ''))) {
      return ok(JSON.stringify({ id: 4711, full_name: verb!.replace(/^repos\//, '') }));
    }
    if (group === 'repo' && verb === 'clone' && args.length === 4 && repositories.has(name!)) {
      const bare = join(dir, 'origin.git');
      const seed = join(dir, 'seed');
      mkdirSync(seed);
      await git(dir, 'init', '-q', '--bare', '-b', 'main', bare);
      await git(seed, 'init', '-q', '-b', 'main');
      writeFileSync(join(seed, 'README.md'), 'toy\n');
      await git(seed, 'add', '.');
      await git(seed, 'commit', '-q', '-m', 'first');
      await git(seed, 'push', '-q', bare, 'main');
      await git(dir, 'clone', '-q', bare, args[3]!);
      return ok();
    }
    if (group === 'repo' && verb === 'delete' && words === `repo delete ${name} --yes` && repositories.delete(name!)) return ok();
    if (words === `run list --repo ${args[3]} --commit ${args[5]} --json status,conclusion`) {
      return ok(JSON.stringify([{ status: 'completed', conclusion: 'success' }]));
    }
    if (group === 'pr' && verb === 'list') {
      const head = args[3]!;
      if (!hub.pulls.some((pull) => pull.headRefName === head)) {
        hub.pulls.push({ number: hub.pulls.length + 1, url: 'u', state: 'OPEN', isDraft: true, headRefName: head, headRefOid: 'abc', baseRefName: 'main', isCrossRepository: false });
      }
      return hub.run(args);
    }
    if (words === `pr checks ${name} --repo ${args[4]}`) return options.red ? { code: 1, stdout: 'All checks\tfail', stderr: '' } : ok();
    if (words === `api ${verb}` && /^repos\/[^/]+\/[^/]+\/issues\/\d+\/comments$/.test(verb!)) {
      return ok(JSON.stringify([{ body: '<!-- apex:review-record -->\n```json\n{"head": "abc"}\n```\n' }]));
    }
    throw new Error(`the toy gh refuses: gh ${words} (in ${cwd})`);
  };

  const turns: Record<string, number> = {};
  let held = true;
  /** the script has listed the tab that is no agent's */
  let listed = false;
  let unseen = 0;
  async function act(worker: ToyWorker): Promise<void> {
    const harness = /[\\/]gh-([a-z]+)\.md$/.exec(worker.brief)?.[1];
    if (harness) {
      orca.says(worker.dispatch, 'gh: not logged in, toy-account\ndone report.json commits=0');
      return orca.settles(worker.dispatch);
    }
    const unit = unitOf(worker);
    const tree = worker.workspace;
    if (options.tab && unit === 'T1' && !listed) {
      orca.terminals.set('term_mine', { title: 'mine', worktree: tree, open: true });
      // at work until the script has seen the tab, since the driver takes the workspace away once it has merged.
      // Not for ever: a script that never looks has to end red, not hang.
      if (++unseen < 500) return;
    }
    // the other thread's builders are still at work when Orca restarts
    if (unit.startsWith('T') && held) return;
    const count = (turns[unit] = (turns[unit] ?? 0) + 1);
    let does: Does = {};
    if (unit === 'B1' && !options.decides && options.told && count === 1) {
      orca.asks(worker.dispatch, 'formal or casual?');
      worker.transcript.push({ role: 'user', blocks: [{ type: 'text', text: ALONE }] });
      does = { reports: true };
    } else if (unit === 'B1' && !options.decides && count === (options.told ? 2 : 1)) {
      does = { asks: 'formal or casual?' };
    }
    await turn(orca, memory, worker, does);
  }

  const said: string[] = [];
  const started: Started = new Map();
  const steps = new Map<string, ToySteps>();
  const drivers = new Set<Promise<unknown>>();

  const lead = async (folder: string) => {
    const home = daemonHome();
    const thread = (await readThread(folder)) as unknown as { id: string; main: string };
    if (!(await memory.resolves(thread.main, 'HEAD'))) {
      memory.init(thread.main, 'main');
      memory.pushed('main');
    }
    const tools = async (): Promise<DriverTools> => ({
      host: { ...host, workspaceCreate: threadTrees.workspaceCreate },
      git: memory,
      command: (repo) => {
        let toy = steps.get(folder);
        if (!toy) {
          const waves = thread.id.endsWith('open-choice') ? [['B1']] : [['T1', 'T2']];
          steps.set(folder, (toy = new ToySteps(repo, join(thread.main, '.git', 'apex'), planFolder(home, thread.main, thread.id), { waves }, memory)));
          // the toy names a run by how many it made: each thread has its own number
          for (let i = 1; i < steps.size; i++) toy.calls.push(['wave', 'new']);
        }
        return toy.command;
      },
      github: (repo) => github(repo, gh),
      now: orca.now,
      sleep: async () => {
        orca.time += 100;
        await pause(20);
      },
      admit: async () => ({ admitted: true, commits: 1 }),
      claudeHome: dir,
    });
    const driver: Promise<unknown> = drive(home, folder, tools).finally(() => {
      drivers.delete(driver);
      started.delete(folder);
    });
    drivers.add(driver);
    // alive while it leads, so that the round does not probe the lock of a driver in this process
    return process.pid;
  };

  /** looks at a closed Orca that are left before it is back */
  let closed = 0;
  let waits = 0;
  const world: World = {
    gh,
    // the script's own looks, not the drivers'
    host: {
      ...host,
      async missing() {
        return closed && closed-- ? 'Orca is not running' : undefined;
      },
      async terminals(workspace) {
        // the real one answers only when Orca is back
        closed = 0;
        const got = await host.terminals(workspace);
        listed ||= got.some(({ id }) => id === 'term_mine');
        return got;
      },
    },
    async apex(cwd, words) {
      const line = words.join(' ');
      if (line === 'model reviewer normal') return ok('opus\n');
      if (line === 'model council normal') return ok('gemini-toy\n');
      if (words.slice(0, 3).join(' ') === 'tags record --check') return ok('record valid\n');
      throw new Error(`the toy apex refuses: apex ${line} (in ${(await apexFolder(cwd)).git})`);
    },
    begin: async () => undefined,
    async wait() {
      waits++;
      await takeRequests(daemonHome());
      await round(daemonHome(), started, lead);
      for (const worker of orca.workers) if (worker.state === 'ready') await act(worker);
      await pause(20);
    },
    async end() {
      await Promise.all(drivers);
    },
    // a wait is five seconds
    now: () => Date.now() + waits * 5000,
    say(line) {
      said.push(line);
      if (/restart Orca/i.test(line)) {
        held = false;
        closed = 2;
      }
    },
    limits: { agents: 12, minutes: 100 },
  };
  /** without `--restart` nothing holds the builders back */
  const release = () => (held = false);
  return { world, orca, repositories, removed, said, release, text: () => said.join('\n') };
}

test('two threads go on after a restart, the question gets its answer, and nothing is left', async () => {
  const w = toys();
  const code = await handPlan(['--restart'], w.world);
  assert.equal(code, 0, w.text());
  for (const line of [
    /both threads ended: yes/,
    /chat of open-choice: opened again/,
    /Orca told an agent that nobody coordinates: no/,
    /gh in the workspace of claude: .*not logged in/,
    /gh in the workspace of antigravity: /,
    /NOT RUN, NOT ARMED: gh in the workspace of codex/,
  ]) assert.match(w.text(), line);
  assert.doesNotMatch(w.text(), /toy-account(?!\/apex-live-)/, 'what gh reached names the account');
  assert.equal(w.repositories.size, 0, `repositories left = ${w.repositories.size}, want 0`);
  assert.ok(w.removed.length >= 4, `workspaces removed = ${w.removed.length}, want the two of the threads and of the harnesses`);
  assert.equal([...w.orca.terminals.values()].filter((terminal) => terminal.open).length, 0, 'a sender is open');
  // the home folder is the one of the senders, and not the script's
  const own = w.orca.repos.filter((path) => path !== '/toy/home');
  assert.ok(own.length, 'the script made no project');
  const visible = own.filter((path) => !w.orca.hidden.has(path)).length;
  assert.equal(visible, 0, `projects of the script left visible = ${visible}, want 0`);
});

test('an agent that chose by itself fails the script', async () => {
  for (const options of [{ decides: true }, { told: true }]) {
    const w = toys(options);
    const code = await handPlan(['--restart'], w.world);
    assert.equal(code, 1, `script with an agent that chose = exit ${code}, want 1\n${w.text()}`);
    assert.match(w.text(), /chose by itself/);
    assert.equal(w.repositories.size, 0, `repositories left = ${w.repositories.size}, want 0`);
  }
});

test('a terminal in a workspace that is no agent’s own fails the script', async () => {
  const w = toys({ tab: true });
  w.release();
  const code = await handPlan(['--codex', 'gpt-toy'], w.world);
  assert.equal(code, 1, `script with a tab of its own in a workspace = exit ${code}, want 1\n${w.text()}`);
  assert.match(w.text(), /terminal .*mine/);
  // without a restart: one thread, and with its model codex is tried too
  assert.match(w.text(), /thread two-tasks .*: done/);
  assert.doesNotMatch(w.text(), /open-choice|NOT RUN/);
});

test('what was made is removed also when the script fails', async () => {
  const w = toys({ red: true });
  w.release();
  const code = await handPlan([], w.world);
  assert.equal(code, 1, w.text());
  assert.match(w.text(), /FAIL: the checks of the pull request of two-tasks are not green/);
  assert.equal(w.repositories.size, 0, `repositories left = ${w.repositories.size}, want 0`);
});

test('a clone that cannot be hidden is named as left behind', async () => {
  const w = toys();
  w.release();
  w.orca.fail('repo hide', { code: 'internal', message: 'busy' });
  const code = await handPlan([], w.world);
  assert.equal(code, 1, w.text());
  assert.match(w.text(), /FAIL: left behind: the clone in the list of projects of Orca: .*busy/);
});

test('more agents or more time than allowed ends the script, and nothing is left', async () => {
  for (const [limits, why] of [
    [{ agents: 1, minutes: 100 }, /FAIL: two-tasks has started 2 agents, at most 1 may be/],
    [{ agents: 12, minutes: 0 }, /FAIL: not within 0 minutes in all/],
  ] as const) {
    const w = toys();
    const code = await handPlan([], { ...w.world, limits });
    assert.equal(code, 1, w.text());
    assert.match(w.text(), why);
    assert.equal(w.repositories.size, 0, `repositories left = ${w.repositories.size}, want 0`);
    assert.ok(w.orca.workers.every((worker) => worker.state !== 'ready'), 'an agent is still at work');
  }
});
