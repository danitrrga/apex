// The driver of one thread: a program of its own that leads the thread until it waits for somebody or has ended. The daemon
// starts it apart, so it lives on when the daemon does not.
import { rm } from 'node:fs/promises';
import { join } from 'node:path';
import { realGit, type Git } from '../build/git.ts';
import { loop, type Job, type Tools } from '../build/loop.ts';
import type { WorktreeRecord } from '../build/runfiles.ts';
import type { Command } from '../build/steps.ts';
import { apexFolder, defaultBranch } from '../core/apex-folder.ts';
import { github, type GitHub } from '../github/github.ts';
import type { Session } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { readText } from '../system/files.ts';
import { hold, isHeld, type Lock } from '../system/locks.ts';
import { startWithFiles } from '../system/processes.ts';
import { findPython } from '../system/programs.ts';
import { planFolder, readEvents, readThread, tell, writeThread, type Event } from './store.ts';

/** after a driver failed, before the next one: twice as long after each failure that follows, up to the most */
const RETRY_MS = 60_000;
const RETRY_MAX_MS = 60 * 60_000;

export type Status = 'queued' | 'running' | 'waiting' | 'stopped' | 'done' | 'needs-owner' | 'failed';

/** `thread.json`. */
export interface Led {
  id: string;
  /** the main checkout of its project */
  main: string;
  /** the version folder that leads it */
  apex: string;
  status: Status;
  why?: string;
  /** its workspace */
  tree?: WorktreeRecord;
  host?: Session;
  /** in the order they were made */
  runs: { kind: 'build' | 'review'; id: string }[];
  /** `after`: the events there were when it was asked */
  question?: { run: string; worker: string; who: { unit: string; role: string }; question: string; since: string; after: number };
  /** why the last driver ended with the thread not done with, and how many in a row did; `after`: the events it began with */
  fault?: { why: string; at: number; times: number; after: number };
}

export interface DriverTools extends Pick<Tools, 'host' | 'admit' | 'now' | 'sleep' | 'claudeHome' | 'git'> {
  /** both for the workspace of the thread */
  command: (repo: string) => Command;
  github: (repo: string) => GitHub;
}

export const lockOf = (folder: string) => join(folder, 'driver.lock');

const asksStop = (events: Event[]) => events.findLast((e) => e.type === 'request.build' || e.type === 'request.stop')?.type === 'request.stop';

function answerTo(thread: Led, events: Event[]): string | undefined {
  if (!thread.question) return undefined;
  const { after, since } = thread.question;
  const answers = events.slice(after).filter((event) => event.type === 'request.answer').map((event) => event.payload as { since: string; text: string });
  return answers.find((answer) => answer.since === since)?.text;
}

/** Whether a driver has something to do for the thread. */
export function movable(thread: Led, events: Event[], now = Date.now()): boolean {
  const { fault } = thread;
  // a stop or an answer that the failed driver has not seen is not kept waiting
  const heard = (e: Event) => e.type === 'request.stop' || e.type === 'request.answer';
  if (fault && now - fault.at < Math.min(RETRY_MS * 2 ** (fault.times - 1), RETRY_MAX_MS) && !events.slice(fault.after).some(heard)) return false;
  switch (thread.status) {
    case 'queued':
    case 'running':
      return true;
    case 'waiting':
      return asksStop(events) || answerTo(thread, events) !== undefined;
    case 'stopped':
      return !asksStop(events);
    default:
      return false;
  }
}

/** The status a person is told: a driver holds the lock while it leads. */
export async function shown(folder: string, thread: Led): Promise<Status> {
  if (isHeld(lockOf(folder))) return 'running';
  return thread.status === 'running' ? 'stopped' : thread.status;
}

/** When the worker of the run asked what it asks now. */
async function askedSince(apex: string, question: NonNullable<Led['question']>): Promise<string | undefined> {
  const state = JSON.parse(await readText(join(apex, 'runs', question.run, 'state.json')));
  return state.workers[question.worker]?.outcome?.since;
}

/** What a thread starts from: never what is checked out, which may hold commits that nobody pushed. */
async function startOf(main: string, git: Git): Promise<string | undefined> {
  const named = await defaultBranch(main);
  for (const name of [...(named ? [named] : []), 'HEAD']) {
    if (await git.resolves(main, `refs/remotes/origin/${name}`)) return `refs/remotes/origin/${name}`;
  }
  return undefined;
}

/**
 * The workspace of the thread: its name is written down first, and looked for by that name before a second one is made.
 * Nothing when there is no branch of origin to start it from.
 */
async function workspace(thread: Led, host: DriverTools['host'], git: Git, save: () => Promise<void>): Promise<WorktreeRecord | undefined> {
  const records = thread.tree ? [thread.tree] : [];
  const known = records[0];
  const name = `thread-${thread.id}`;
  if (known?.path) return known;
  if (known) {
    const found = await git.worktreeOf(thread.main, known.branch!);
    if (found) {
      known.path = found;
      known.id = (await host.workspaceNamed(name, found)) ?? null;
      await save();
      return known;
    }
    records.pop();
  }
  const base = await startOf(thread.main, git);
  if (!base) return undefined;
  return git.makeWorktree(host, records, async () => {
    thread.tree = records[0];
    await save();
  }, {
    repoCheckout: thread.main, name, base,
    branch: `factory/${thread.id}`, role: 'thread', unit: thread.id, attempt: 1, comment: `thread ${thread.id}`,
  });
}

async function lead(home: string, folder: string, thread: Led, tools: DriverTools, save: () => Promise<void>): Promise<void> {
  const events = await readEvents(folder);
  // one that was running may have agents at work, which the loop ends
  if (asksStop(events) && thread.status !== 'running') {
    thread.status = 'stopped';
    return;
  }
  const answer = answerTo(thread, events);
  thread.status = 'running';
  await save();
  const { apex } = await apexFolder(thread.main);
  const tree = await workspace(thread, tools.host, tools.git ?? realGit, save);
  if (!tree) {
    thread.status = 'needs-owner';
    thread.why = 'no default branch of origin is known here: name one that origin has as `project.default_branch` in .claude/apex.json, or run `git remote set-head origin -a`';
    return;
  }
  const session = (thread.host = await tools.host.open(thread.host, `apex thread ${thread.id}`));
  await save();
  try {
    const driven = loop({
      ...tools, command: tools.command(tree.path!), github: tools.github(tree.path!),
      stopped: async () => asksStop(await readEvents(folder)),
      told: ({ key, text }) => tell(folder, text, key),
    });
    // a driver cut right after the same worker asked again would hand it the answer to the last question
    const given = answer !== undefined && (await askedSince(apex, thread.question!)) === thread.question!.since
      ? { worker: thread.question!.worker, text: answer }
      : undefined;
    for (const entry of ['build', 'review'] as const) {
      const job: Job = {
        apex, repo: tree.path!, mainCheckout: thread.main, partDir: planFolder(home, thread.main, thread.id), branch: tree.branch!,
        thread: true, session, run: thread.runs.findLast((run) => run.kind === entry)?.id, answer: given,
        began: async (id) => {
          if (!thread.runs.some((run) => run.id === id)) thread.runs.push({ kind: entry, id });
          await save();
        },
      };
      const got = await driven[entry](job);
      if (got.kind === 'asking') {
        const { worker, who, question, since } = got;
        thread.status = 'waiting';
        thread.question = { run: got.run, worker, who, question, since, after: (await readEvents(folder)).length };
        return;
      }
      thread.status = got.kind;
      thread.why = got.why;
      if (got.kind !== 'done') break;
      if (entry === 'build') thread.status = 'running';
    }
    delete thread.question;
    // what waits for the owner keeps its plan
    if (thread.status === 'done' || thread.status === 'failed') {
      await rm(planFolder(home, thread.main, thread.id), { recursive: true, force: true, maxRetries: 10 });
    }
  } finally {
    // the thread is done or waits already
    await tools.host.close(session).catch((error: Error) => tell(folder, `its sender could not be closed: ${error.message}`));
  }
}

/**
 * Leads the thread of `folder` as far as it goes. `held`: another driver leads it. `idle`: there is nothing to do. A failure is
 * written on the thread, and the daemon starts another driver later.
 */
export async function drive(home: string, folder: string, tools: () => Promise<DriverTools>): Promise<Status | 'held' | 'idle'> {
  let lock: Lock;
  try {
    lock = await hold(lockOf(folder), 200); // a probe holds it for an instant
  } catch (error) {
    if ((error as Error).name === 'TimeoutError') return 'held';
    throw error;
  }
  try {
    const thread = (await readThread(folder)) as Led | undefined;
    const events = await readEvents(folder);
    if (!thread || !movable(thread, events)) return 'idle';
    const times = (thread.fault?.times ?? 0) + 1;
    delete thread.fault;
    const save = () => writeThread(folder, { ...thread });
    try {
      await lead(home, folder, thread, await tools(), save);
    } catch (error) {
      thread.fault = { why: (error as Error).message, at: Date.now(), times, after: events.length };
    }
    await save();
    return thread.status;
  } finally {
    lock.close();
  }
}

/** `apex <words>` in `repo`, apart from the driver; a step is told the file of its lock. */
export const stepsIn = (python: string, apex: string, repo: string): Command => (words, files) =>
  startWithFiles(python, [apex, ...words], files, { cwd: repo, ...(files.lock ? { env: { ...process.env, APEX_STEP_LOCK: files.lock } } : {}) });

/** The real steps, host and GitHub, with the Apex of this version folder. */
async function realTools(): Promise<DriverTools> {
  const python = await findPython();
  if (!python) throw new Error('no Python that runs is on PATH, and the judging steps need one');
  const apex = join(import.meta.dirname, '../..', 'bin', 'apex');
  return {
    host: orcaHost(),
    command: (repo) => stepsIn(python, apex, repo),
    github: (repo) => github(repo),
  };
}

if (import.meta.main) {
  const [home, folder] = process.argv.slice(2);
  await drive(home!, folder!, realTools);
}
