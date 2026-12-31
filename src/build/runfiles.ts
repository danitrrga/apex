// referent: apex lib/apex/execute/run.py (spawn_state, Run.record, Run.save, Run.note, lock_branch, steps) and cleanup.py
// (lock_path): state.json and the lock of a branch in the form today's commands read, rewritten.
import { createHash } from 'node:crypto';
import { mkdir, readdir } from 'node:fs/promises';
import { join } from 'node:path';
import { readText, writeWhole } from '../system/files.ts';
import { hold, type Lock } from '../system/locks.ts';

export interface WorkerRecord {
  unit: string;
  role: string;
  worktree: string;
  dispatch: string | null;
  state: string | null;
  released: boolean;
  line: string | null;
  started: number;
  idle_since: number | null;
  agent: string | null;
  model: string | null;
  attempt: number;
  report: string | null;
  settled_since: number | null;
  asking: number | null;
  asked_idle: boolean | null;
  ask_since: number | null;
}

export function newWorker(known: Pick<WorkerRecord, 'unit' | 'role' | 'worktree' | 'attempt'>): WorkerRecord {
  return {
    ...known,
    dispatch: null, state: null, released: false, line: null, started: Date.now() / 1000, idle_since: null, agent: null,
    model: null, report: null, settled_since: null, asking: null, asked_idle: null, ask_since: null,
  };
}

export interface WorktreeRecord {
  path: string | null;
  branch: string | null;
  id: string | null;
  role: string;
  unit: string;
  attempt: number;
}

export interface RunState {
  run: string;
  branch: string;
  part_dir: string;
  pid: number;
  /** needs-owner with no result: it waits for somebody and goes on */
  state: 'active' | 'done' | 'failed' | 'needs-owner';
  step: string;
  orca_run: string | null;
  terminal: string | null;
  terminal_made: boolean;
  repo_added: boolean;
  workers: Record<string, WorkerRecord>;
  worktrees: WorktreeRecord[];
  steps: unknown[];
  /** what `apex wave new` printed */
  args: Record<string, unknown>;
  flags: Record<string, unknown>;
  forwarded: Record<string, string>;
  announced: string[];
  events: string[];
  wave_ci: Record<string, unknown>;
  fallback: { model: string; why: string } | null;
  result: { status: string; why: string; kept: unknown[]; removed: unknown[]; leftover: unknown[] } | null;
  started: number;
}

export interface RunFiles {
  folder: string;
  state: RunState;
  /** a progress line, of which the last eight are kept for `wave list --json` */
  note(line: string): void;
  save(): Promise<void>;
  close(): void;
}

async function lockBranch(runs: string, branch: string): Promise<Lock> {
  const path = join(runs, `.lock-${createHash('sha1').update(branch).digest('hex').slice(0, 16)}.db`);
  try {
    return await hold(path, 200); // a probe holds it for an instant
  } catch (error) {
    if ((error as Error).name !== 'TimeoutError') throw error;
    throw new Error(`another run on ${branch} is starting or running (lock ${path})`);
  }
}

/**
 * The files of a run in Apex's folder, made or taken up again, with the lock of its branch held until `close`. A run with no
 * result yet is active.
 */
export async function openRun(apex: string, first: Pick<RunState, 'run' | 'branch' | 'part_dir' | 'args' | 'flags'>): Promise<RunFiles> {
  const runs = join(apex, 'runs');
  const folder = join(runs, first.run);
  const path = join(folder, 'state.json');
  await mkdir(folder, { recursive: true });
  const lock = await lockBranch(runs, first.branch);
  try {
    const old = await readText(path).catch((error: NodeJS.ErrnoException) => {
      if (error.code === 'ENOENT') return undefined;
      throw error;
    });
    const state: RunState = old
      ? (JSON.parse(old) as RunState)
      : {
          ...first,
          pid: process.pid, state: 'active', step: 'start', orca_run: null, terminal: null, terminal_made: true, repo_added: false,
          workers: {}, worktrees: [], steps: [], forwarded: {}, announced: [], events: [], wave_ci: {}, fallback: null,
          result: null, started: Date.now() / 1000,
        };
    state.pid = process.pid;
    if (!state.result) state.state = 'active';
    const files: RunFiles = {
      folder,
      state,
      note: (line) => {
        state.events = [...state.events, line.trim().split(/\s+/).join(' ').slice(0, 200)].slice(-8);
      },
      save: () => writeWhole(path, `${JSON.stringify(state, null, 1)}\n`),
      close: () => lock.close(),
    };
    await files.save();
    return files;
  } catch (error) {
    lock.close();
    throw error;
  }
}

/** The calls that the judging commands wrote into the run's folder, oldest first; a file that cannot be read is left out. */
export async function readSteps(folder: string): Promise<Record<string, unknown>[]> {
  const names = await readdir(folder).catch((error: NodeJS.ErrnoException) => {
    if (error.code === 'ENOENT') return [];
    throw error;
  });
  const found: Record<string, unknown>[] = [];
  for (const name of names.filter((n) => /^\d+-/.test(n)).sort((a, b) => parseInt(a) - parseInt(b))) {
    try {
      found.push(JSON.parse(await readText(join(folder, name))));
    } catch {
      // half written or not JSON: no result
    }
  }
  return found;
}
