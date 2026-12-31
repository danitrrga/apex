// A lock that Python and Node both hold and see: a small SQLite file under BEGIN EXCLUSIVE, free as soon as its holder dies.
import { existsSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { setTimeout as pause } from 'node:timers/promises';

export interface Lock {
  close(): void;
}

/**
 * The lock, or undefined when somebody still holds it after `waitMs`. Only SQLite's "busy" (5) says so; every other error is
 * thrown.
 */
function take(path: string, waitMs = 0): Lock | undefined {
  const db = new DatabaseSync(path, { timeout: waitMs });
  try {
    db.exec('BEGIN EXCLUSIVE');
    return {
      close: () => {
        if (db.isOpen) db.close();
      },
    };
  } catch (error) {
    db.close();
    if (((error as { errcode?: number }).errcode ?? 0) % 256 !== 5) throw error;
    return undefined;
  }
}

/** Holds `path`, waiting for another holder: a TimeoutError after `timeoutMs` (0: ask once; none: no limit). */
export async function hold(path: string, timeoutMs = Infinity): Promise<Lock> {
  const deadline = performance.now() + timeoutMs;
  for (;;) {
    const lock = take(path);
    if (lock) return lock;
    if (performance.now() >= deadline) {
      throw Object.assign(new Error(`another process still holds ${path} after ${timeoutMs} ms`), { name: 'TimeoutError' });
    }
    await pause(10);
  }
}

/**
 * Whether somebody holds `path` now (it is not kept); undefined when there is no file. The wait blocks the whole program, and
 * is for another probe, which holds the lock for an instant: where "held" is only asked again, `waitMs` is 0.
 */
export function isHeld(path: string, waitMs = 200): boolean | undefined {
  if (!existsSync(path)) return undefined;
  const lock = take(path, waitMs);
  lock?.close();
  return !lock;
}
