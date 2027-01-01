// The daemon: it takes the requests, sees which threads may move and starts a driver for each. It leads no thread itself, so
// it can end at any moment and a new one goes on.
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { readText, writeWhole } from '../system/files.ts';
import { hold, isHeld, type Lock } from '../system/locks.ts';
import { isAlive, startApart } from '../system/processes.ts';
import { lockOf, movable, type Led } from './driver.ts';
import { takeRequests } from './requests.ts';
import { readEvents, readThread, threadFolders } from './store.ts';

const ROUND_MS = 2_000;
/** how long a driver that was started may be without its lock */
const STARTING_MS = 10_000;

/** Starts a driver for the thread of `folder` and gives its pid. */
export type Start = (folder: string, thread: Led) => Promise<number>;

const say = (error: unknown) => process.stderr.write(`apex daemon: ${(error as Error).message}\n`);

/** The driver that a daemon started last for a thread. */
export type Started = Map<string, { pid: number; at: number }>;

export async function round(home: string, started: Started, start: Start, now = Date.now): Promise<void> {
  // requests that cannot be read at all hold up no thread
  await takeRequests(home).catch(say);
  for (const folder of await threadFolders(home)) {
    try {
      // the lock says whether a driver leads. Before it holds it only its number does, which another program may get later
      if (isHeld(lockOf(folder), 0)) continue;
      const last = started.get(folder);
      if (last && now() - last.at < STARTING_MS && isAlive(last.pid)) continue;
      const thread = (await readThread(folder)) as Led | undefined;
      if (thread && movable(thread, await readEvents(folder))) started.set(folder, { pid: await start(folder, thread), at: now() });
    } catch (error) {
      say(error);
    }
  }
}

const lockFile = (home: string) => join(home, 'daemon.lock');

/** The pid of the daemon of `home` while one runs. */
export async function daemonPid(home: string): Promise<number | undefined> {
  if (!isHeld(lockFile(home))) return undefined;
  return (JSON.parse(await readText(join(home, 'daemon.json'))) as { pid: number }).pid;
}

export interface Serve {
  start?: Start;
  sleep?: (ms: number) => Promise<unknown>;
  signal?: AbortSignal;
}

/** Goes round until `signal`. False, at once, when a daemon runs already. */
export async function serve(home: string, { start, sleep = pause, signal }: Serve = {}): Promise<boolean> {
  await mkdir(home, { recursive: true });
  let lock: Lock;
  try {
    lock = await hold(lockFile(home), 200); // a probe holds it for an instant
  } catch (error) {
    if ((error as Error).name === 'TimeoutError') return false;
    throw error;
  }
  try {
    await writeWhole(join(home, 'daemon.json'), JSON.stringify({ pid: process.pid }));
    const started: Started = new Map();
    // the driver of the thread's own version
    const real: Start = (folder, thread) => startApart(process.execPath, [join(thread.apex, 'src', 'daemon', 'driver.ts'), home, folder], { cwd: home });
    while (!signal?.aborted) {
      await round(home, started, start ?? real).catch(say);
      await sleep(ROUND_MS);
    }
    return true;
  } finally {
    lock.close();
  }
}
