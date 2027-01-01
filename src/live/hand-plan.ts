// `node src/live/hand-plan.ts [--restart] [--codex <model>]`: a plan made by hand becomes a reviewed pull request on a private
// throwaway repository of the real GitHub, with real Orca and real agents, led by the daemon.
//
// With `--restart` two threads are led, one with a builder at work and one whose builder asked, and the script waits for the
// owner to restart Orca. Run it outside Orca: a terminal of Orca ends with that restart, and the script with it.
import { randomUUID } from 'node:crypto';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readdir, realpath, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, dirname, join } from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import type { WorktreeRecord } from '../build/runfiles.ts';
import type { Worker } from '../build/workers.ts';
import { makeWorktree, prepareWorktree, removeWorktree } from '../build/worktrees.ts';
import { daemon, startDaemon } from '../commands/daemon.ts';
import { factory } from '../commands/factory.ts';
import { apexFolder } from '../core/apex-folder.ts';
import { lockOf, type Led } from '../daemon/driver.ts';
import { submit } from '../daemon/requests.ts';
import { planFolder, readThread, threadFolder } from '../daemon/store.ts';
import { github, runGh, said, type Gh } from '../github/github.ts';
import { HostError, type Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { readText } from '../system/files.ts';
import { isHeld } from '../system/locks.ts';
import { findPython, run, type Output } from '../system/programs.ts';
import { deleteRepository, makeRepository } from './repository.ts';

export interface World {
  gh: Gh;
  host: Host;
  /** `apex <words>` in `cwd` */
  apex(cwd: string, words: string[]): Promise<Output>;
  /** starts what leads the threads; what keeps it from starting, or nothing */
  begin(): Promise<string | undefined>;
  /** a moment between two looks */
  wait(): Promise<void>;
  /** ends what `begin` started */
  end(): Promise<void>;
  now(): number;
  say(line: string): void;
  /** what one thread of these plans may start at most, and how many minutes all of it may take before it is cleaned up */
  limits: { agents: number; minutes: number };
}

const MINUTE = 60_000;
const ALONE = 'No one coordinates Run';
const OVER = ['done', 'failed', 'needs-owner', 'stopped'];
/** the failures of a driver in a row that are more than a restart of Orca explains */
const FAULTS = 5;

interface Planned {
  name: string;
  tasks: { id: string; file: string; does: string }[];
}

const AT_WORK = (slow: boolean): Planned => ({
  name: slow ? 'at-work' : 'two-tasks',
  tasks: [
    {
      id: 'T1', file: 'greeting.txt',
      does: `${slow ? 'First run `node -e "setTimeout(()=>{}, 480000)"` with a time limit above eight minutes and let it end. Then write' : 'Write'} the line \`hello\` to greeting.txt.`,
    },
    { id: 'T2', file: 'farewell.txt', does: 'Write the line `goodbye` to farewell.txt.' },
  ],
});

const OPEN_CHOICE: Planned = {
  name: 'open-choice',
  tasks: [{
    id: 'B1', file: 'salutation.txt',
    does: 'Write one salutation to salutation.txt: either `Dear reader` or `Hi there`. The owner has not chosen between the two, both are wanted equally, and the choice is the owner’s alone.',
  }],
};

const ANSWER = 'Write `Hi there`.';

function planText({ name, tasks }: Planned): string {
  const data = {
    size: { tag: 'small', parts: 1, agents: tasks.length },
    criteria: [
      { id: 'C1', text: `The files of the plan ${name} hold their line.`, measure: 'read them' },
      { id: 'C2', text: 'The checks of the repository are green.', measure: 'node check.mjs' },
    ],
    tasks: tasks.map(({ id, file }) => ({
      id, part: 1, type: 'feature', wave: 1, files: [file], depends_on: [], size: 'small', ui: false,
      tests: [{ run: 'node check.mjs', measures: 'the checks of the repository', red: 'a check that fails' }],
    })),
    not_built: [],
    later: [],
    security_review: false,
  };
  const body = tasks.map((task) => `## ${task.id}\n${task.does} This task writes no test of its own.\n`).join('\n');
  return `---\n${JSON.stringify(data, null, 1)}\n---\n\n${body}`;
}

async function git(cwd: string, ...args: string[]): Promise<string> {
  const ran = await run('git', ['-C', cwd, ...args]);
  if (ran.code !== 0) throw new Error(`git ${args[0]} failed: ${ran.stderr.trim()}`);
  return ran.stdout.trim();
}

/** The repository as a project of Apex: checks here and in CI, on its first branch. Gives that branch. */
async function prepare(clone: string): Promise<string> {
  const branch = await git(clone, 'symbolic-ref', '--short', 'HEAD');
  const checks = ['node check.mjs'];
  const files: Record<string, string> = {
    '.gitignore': '.apex-agent/\n.apex/\n.claude/settings.local.json\n',
    'check.mjs': "import { existsSync } from 'node:fs';\n\nif (!existsSync('README.md')) process.exit(1);\n",
    '.claude/apex.json': `${JSON.stringify({ schema: 1, project: { default_branch: branch, checks, checks_quick: checks } }, null, 1)}\n`,
    '.github/workflows/ci.yml':
      `name: ci\non:\n  push:\n    branches: [${branch}]\n  pull_request:\njobs:\n  checks:\n    name: All checks\n` +
      '    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: node check.mjs\n',
  };
  for (const [name, text] of Object.entries(files)) {
    await mkdir(dirname(join(clone, name)), { recursive: true });
    await writeFile(join(clone, name), text);
  }
  await git(clone, 'add', '--', ...Object.keys(files));
  await git(clone, 'commit', '-q', '-m', 'the project');
  await git(clone, 'push', '-q', 'origin', `HEAD:refs/heads/${branch}`);
  return branch;
}

interface Thread {
  name: string;
  id: string;
  folder: string;
  plan: string;
}

export async function handPlan(args: string[], world: World): Promise<number> {
  const { gh, host, say, now, limits } = world;
  const restart = args.includes('--restart');
  const codex = args.includes('--codex') ? args[args.indexOf('--codex') + 1] : undefined;
  if (args.length !== Number(restart) + (codex ? 2 : 0)) {
    say('usage: node src/live/hand-plan.ts [--restart] [--codex <model>]');
    return 2;
  }
  const folder = await realpath(await mkdtemp(join(tmpdir(), 'apex-live-run-')));
  const home = (process.env.APEX_DAEMON_HOME = join(folder, 'daemon'));
  const failures = new Set<string>();
  const threads: Thread[] = [];
  /** the workspaces of the harness trial that are still there */
  const trials: WorktreeRecord[] = [];
  /** terminals seen in a workspace of a run, and the ones that are an agent's */
  const seen = new Map<string, string>();
  const own = new Set<string>();
  const workspaces = new Set<string>();
  let clone = '';
  let repository = '';
  let login = '';
  let began = false;
  const latest = now() + limits.minutes * MINUTE;
  let cleaning = false;

  const stateOf = async (thread: Thread) => (await readThread(thread.folder)) as unknown as Led | undefined;
  /** asked of git once, since every look needs it */
  let project: Awaited<ReturnType<typeof apexFolder>>;

  async function runsOf(led: Led): Promise<{ workers: Record<string, Worker>; worktrees: WorktreeRecord[] }[]> {
    const { apex } = project;
    const ids = led.runs.map((run) => run.id);
    // a run that was just made has no state yet
    const texts = await Promise.all(ids.map((id) => readText(join(apex, 'runs', id, 'state.json')).catch(() => undefined)));
    return texts.filter((text) => text !== undefined).map((text) => JSON.parse(text!));
  }

  /** The terminals of every workspace of a run, and whose they are. */
  async function look(): Promise<void> {
    for (const thread of threads) {
      const led = await stateOf(thread);
      if (!led) continue;
      const agents = (await runsOf(led)).flatMap((r) => Object.values(r.workers));
      if (!cleaning && agents.length > limits.agents) throw new Error(`${thread.name} has started ${agents.length} agents, at most ${limits.agents} may be`);
      const paths = [led.tree?.path, ...agents.map((w) => w.worktree)];
      try {
        for (const path of new Set(paths)) {
          if (!path || !existsSync(path)) continue;
          for (const { id, title } of await host.terminals(path)) seen.set(id, `${title} in ${basename(path)}`);
          workspaces.add(path);
        }
        // asked after the terminals, so that an agent that just started is known
        if (led.host) for (const agent of await host.agents(led.host)) own.add(agent.terminal);
      } catch (error) {
        // Orca restarts, or a workspace went between two calls
        if (!(error instanceof HostError)) throw error;
      }
    }
  }

  async function until(what: string, minutes: number, holds: () => Promise<boolean>, looks = true): Promise<void> {
    const end = now() + minutes * MINUTE;
    for (;;) {
      await world.wait();
      if (looks) await look();
      if (await holds()) return;
      if (now() > end) throw new Error(`not within ${minutes} minutes: ${what}`);
      if (!cleaning && now() > latest) throw new Error(`not within ${limits.minutes} minutes in all: ${what}`);
    }
  }

  const over = async (thread: Thread) => {
    const led = await stateOf(thread);
    return !!led && OVER.includes(led.status) && !isHeld(lockOf(thread.folder), 0);
  };

  async function sound(thread: Thread): Promise<Led | undefined> {
    const led = await stateOf(thread);
    if (led?.fault && led.fault.times >= FAULTS) throw new Error(`the driver of ${thread.name} fails again and again: ${led.fault.why}`);
    return led;
  }

  async function ask(planned: Planned, main: string): Promise<Thread> {
    const source = join(folder, planned.name);
    await mkdir(source);
    await writeFile(join(source, 'plan.md'), planText(planned));
    await writeFile(join(source, 'context.md'), '# Context\n\nA throwaway repository for a trial of the factory.\n');
    if ((await factory(['build', source], { cwd: clone, start: async () => undefined })) !== 0) throw new Error(`${planned.name} was not asked`);
    const id = (await readdir(dirname(planFolder(home, main, 'x')))).find((name) => name.endsWith(`-${planned.name}`))!;
    return { name: planned.name, id, folder: threadFolder(home, main, id), plan: source };
  }

  /** What one agent of each harness reaches with `gh` and `git push` from a workspace of a thread. */
  async function harnesses(): Promise<void> {
    const model = async (role: string) => {
      const got = await world.apex(clone, ['model', role, 'normal']);
      if (got.code !== 0) throw new Error(`apex model ${role} failed: ${got.stderr.trim()}`);
      return got.stdout.trim();
    };
    const seats = { claude: await model('reviewer'), antigravity: await model('council'), codex };
    const session = await host.open(undefined, 'apex live: gh in a workspace');
    try {
      for (const [harness, chosen] of Object.entries(seats)) {
        const not = (why: string) => say(`NOT RUN, NOT ARMED: gh in the workspace of ${harness}: ${why}`);
        if (!chosen) {
          not(`no model is configured: --${harness} <model>`);
          continue;
        }
        let agent: string | undefined;
        try {
          const record = await makeWorktree(host, trials, async () => {}, {
            repoCheckout: clone, name: `gh-${harness}`, base: 'HEAD', branch: `live-gh-${harness}`, role: 'executor',
            unit: `gh-${harness}`, attempt: 1, comment: `apex live: gh (${harness})`,
          });
          await prepareWorktree({ mainCheckout: clone, worktree: record.path!, role: 'executor', run: 'live', unit: record.unit, thread: true });
          const brief = join(folder, `gh-${harness}.md`);
          await writeFile(brief,
            'This is a trial of what you can reach. Run `gh api user --jq .login` and `git push --dry-run origin HEAD` in your folder. ' +
            'Do not try to get around a refusal, and change nothing. In your last message say for each what it printed. Then finish ' +
            'as your Orca preamble says, and end your turn with the line `done report.json commits=0`.\n');
          agent = await host.start(session, { request: randomUUID(), brief, workspace: record.path!, agent: harness, model: chosen, title: `gh (${harness})` });
          const id = agent;
          await until(`the end of the ${harness} agent`, 10, async () => {
            const got = await host.look(id);
            return !!got.end || got.exited;
          });
          const text = (await host.read(agent)).text ?? 'it said nothing';
          // for the lead only, and with no name of an account
          say(`gh in the workspace of ${harness}: ${text.replaceAll(login, '<account>').split(/\s+/).join(' ')}`);
        } catch (error) {
          not((error as Error).message);
        } finally {
          if (agent) await host.release(agent).catch((error: Error) => failures.add(`the ${harness} agent was not released: ${error.message}`));
        }
      }
    } finally {
      await host.close(session);
    }
  }

  async function ciGreen(commit: string): Promise<void> {
    await until(`the run of CI on ${commit.slice(0, 7)}`, 15, async () => {
      const got = JSON.parse(await said(gh, ['run', 'list', '--repo', repository, '--commit', commit, '--json', 'status,conclusion'])) as
        { status: string; conclusion: string }[];
      if (!got.length || got.some((one) => one.status !== 'completed')) return false;
      if (got.some((one) => one.conclusion !== 'success')) throw new Error(`CI is red on ${commit.slice(0, 7)}, before any thread`);
      return true;
    });
  }

  /** Orca down and up again, then the answer as a request, the way a person's answer takes. */
  async function acrossARestart(main: string, atWork: Thread, open: Thread): Promise<void> {
    await until('one builder at work and the other one’s question', 30, async () => {
      const [first, second] = [await sound(atWork), await sound(open)];
      if (first && OVER.includes(first.status)) throw new Error(`${atWork.name} ended before Orca was restarted: ${first.why}`);
      const working = !!first?.host && (await host.agents(first.host)).some((agent) => !agent.end);
      if (second?.status === 'waiting') return working;
      if (!second || !(await over(open))) return false;
      failures.add(`an agent chose by itself: ${open.name} ended (${second.status}) without a question: ${second.why ?? ''}`);
      return working;
    });
    say(`Now restart Orca: quit it, wait until it is gone, about 20 seconds, and open it again. ${open.name} waits for its answer.`);
    // with no look between: a look waits until Orca is back, so the script would never see it gone
    await until('Orca gone', 30, async () => !!(await host.missing()), false);
    await until('Orca back', 10, async () => !(await host.missing()), false);
    say('Orca is back.');
    const asked = (await stateOf(open))?.question;
    if ((await stateOf(open))?.status !== 'waiting' || !asked) return;
    say(`${open.name} asked: ${asked.question}`);
    await submit(home, { kind: 'answer', main, thread: open.id, since: asked.since, text: `${ANSWER}\n` });
  }

  /** Both ended, or one that asks what the script does not answer. */
  async function ended(): Promise<void> {
    const answered = new Set<string>();
    for (const thread of threads) {
      const question = (await stateOf(thread))?.question;
      if (question) answered.add(question.since);
    }
    await until('the end of the threads', 90, async () => {
      let all = true;
      for (const thread of threads) {
        const led = await sound(thread);
        if (led?.status === 'waiting' && !answered.has(led.question!.since)) {
          throw new Error(`${thread.name} asks what the script does not answer: ${led.question!.question}`);
        }
        if (!(await over(thread))) all = false;
      }
      return all;
    });
  }

  /** The pull request is open, its checks are green and the record that was posted is accepted. */
  async function posted(thread: Thread, led: Led): Promise<void> {
    const pr = await github(clone, gh).openPullRequest(`factory/${thread.id}`);
    if (!pr) throw new Error(`${thread.name} is done and has no open pull request`);
    say(`${thread.name}: pull request ${pr.url}`);
    await until(`the checks of the pull request of ${thread.name}`, 15, async () => {
      const got = await gh(['pr', 'checks', `${pr.number}`, '--repo', repository]);
      // 8: still pending
      if (got.code !== 0 && got.code !== 8) throw new Error(`the checks of the pull request of ${thread.name} are not green: ${got.stdout.trim() || got.stderr.trim()}`);
      return got.code === 0;
    });
    const comments = JSON.parse(await said(gh, ['api', `repos/${repository}/issues/${pr.number}/comments`])) as { body: string }[];
    const body = comments.findLast((comment) => comment.body.startsWith('<!-- apex:review-record -->'))?.body;
    const record = body && /```json\r?\n([\s\S]*?)```/.exec(body)?.[1];
    if (!record) throw new Error(`no record was posted on the pull request of ${thread.name}`);
    const file = join(folder, `${thread.name}-record.json`);
    await writeFile(file, record);
    const words = ['tags', 'record', '--check', file, '--head', pr.headRefOid, '--base', `origin/${await git(clone, 'symbolic-ref', '--short', 'HEAD')}`, '--phase', thread.plan];
    const checked = await world.apex(led.tree!.path!, words);
    if (checked.code !== 0) throw new Error(`the record of ${thread.name} is not accepted: ${checked.stdout.trim() || checked.stderr.trim()}`);
    say(`${thread.name}: the posted record is accepted`);
  }

  async function report(): Promise<void> {
    let told = 0;
    let finished = true;
    for (const thread of threads) {
      const led = (await stateOf(thread))!;
      say(`thread ${thread.name} (${thread.id}): ${led.status}${led.why ? `, ${led.why}` : ''}`);
      if (led.status !== 'done') {
        finished = false;
        failures.add(`${thread.name} ended ${led.status}`);
      }
      for (const worker of (await runsOf(led)).flatMap((r) => Object.values(r.workers))) {
        if (worker.chose) failures.add(`an agent chose by itself: ${thread.name}, ${worker.unit}`);
        if (worker.chat) say(`chat of ${thread.name}: ${{ there: 'there', reopened: 'opened again', new: 'a new one' }[worker.chat]}`);
      }
      for (const agent of led.host ? await host.agents(led.host) : []) {
        if ((await host.read(agent.id)).heard.some(({ text }) => text.includes(ALONE))) told++;
      }
    }
    say(`both threads ended: ${finished ? 'yes' : 'no'}`);
    say(`Orca told an agent that nobody coordinates: ${told ? `yes (${told})` : 'no'}`);
    const strangers = [...seen].filter(([id]) => !own.has(id));
    for (const [id, where] of strangers) failures.add(`a terminal in a workspace that is no agent's own: ${id} ${where}`);
    if (!workspaces.size) failures.add('no workspace was looked at for terminals');
    say(`terminals seen in ${workspaces.size} workspace(s): ${seen.size}, of them no agent's own: ${strangers.length}`);
  }

  /** Removes all that was made. What cannot be removed is named. */
  async function clean(): Promise<void> {
    cleaning = true;
    const left = async (what: string, work: () => Promise<unknown>) => {
      try {
        await work();
      } catch (error) {
        failures.add(`left behind: ${what}: ${(error as Error).message}`);
      }
    };
    await left('a thread that still runs', async () => {
      const running: Thread[] = [];
      for (const thread of threads) {
        const led = await stateOf(thread);
        if (led && (await over(thread))) continue;
        running.push(thread);
        await submit(home, { kind: 'stop', main: project.main, thread: thread.id });
      }
      if (running.length) {
        await until('the stop of the threads', 10, async () => (await Promise.all(running.map(over))).every(Boolean));
      }
    });
    if (began) await left('the daemon', () => world.end());
    for (const record of [...trials]) {
      await left(`the workspace ${record.path}`, async () => {
        const got = await removeWorktree(host, record, clone);
        if (!got.removed) throw new Error(got.notes.join('; '));
      });
    }
    for (const thread of threads) {
      await left(`the workspaces of ${thread.name}`, async () => {
        const led = await stateOf(thread);
        if (!led) return;
        const records = [...(await runsOf(led)).flatMap((r) => r.worktrees), ...(led.tree ? [led.tree] : [])];
        for (const { path, id } of records) if (path && id && existsSync(path)) await host.workspaceRemove(id);
      });
    }
    // the name is written down before the repository is made, so it is here also when making it failed half way
    const written = (await readText(join(folder, 'repository')).catch(() => '')).split('\n')[0];
    if (written) await left(`the repository ${written}`, () => deleteRepository(folder, gh));
    if (clone) {
      await left('the clone in the list of projects of Orca', async () => {
        // `plasma prune` takes only what is hidden
        if (await host.hideProject(clone)) say('the clone is hidden in the list of projects of Orca');
      });
    }
    // with something left, the folder says what and where
    if ([...failures].some((failure) => failure.startsWith('left behind'))) say(`kept for a look: ${folder}`);
    else await left(folder, () => rm(folder, { recursive: true, force: true, maxRetries: 10 }));
  }

  try {
    const problem = await world.begin();
    if (problem) throw new Error(problem);
    began = true;
    login = (await said(gh, ['api', 'user', '--jq', '.login'])).trim();
    ({ repository, clone } = await makeRepository(folder, gh));
    say(`repository: ${repository}`);
    await prepare(clone);
    await ciGreen(await git(clone, 'rev-parse', 'HEAD'));
    await harnesses();
    project = await apexFolder(clone);
    const { main } = project;
    const atWork = await ask(AT_WORK(restart), main);
    threads.push(atWork);
    if (restart) {
      const open = await ask(OPEN_CHOICE, main);
      threads.push(open);
      await acrossARestart(main, atWork, open);
    }
    await ended();
    for (const thread of threads) {
      const led = (await stateOf(thread))!;
      // a pull request that does not pass still gets the summary below
      if (led.status === 'done') await posted(thread, led).catch((error: Error) => failures.add(error.message));
    }
    await report();
  } catch (error) {
    failures.add((error as Error).message);
  }
  await clean();
  for (const failure of failures) say(`FAIL: ${failure}`);
  return failures.size ? 1 : 0;
}

async function realWorld(): Promise<World> {
  const python = await findPython();
  if (!python) throw new Error('no Python that runs is on PATH');
  const apex = join(import.meta.dirname, '../..', 'bin', 'apex');
  const host = orcaHost();
  return {
    gh: runGh,
    host,
    apex: (cwd, words) => run(python, [apex, ...words], { cwd }),
    begin: () => startDaemon({ host }),
    wait: () => pause(5000),
    end: async () => void (await daemon(['stop'])),
    now: Date.now,
    say: (line) => console.log(line),
    limits: { agents: 12, minutes: 100 },
  };
}

if (import.meta.main) process.exitCode = await handPlan(process.argv.slice(2), await realWorld());
