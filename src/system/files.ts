// referent: apex lib/apex/sysutil.py (_retried, replace, read_json, open_append, write_private): the rules, rewritten.
import { randomBytes } from 'node:crypto';
import { realpathSync } from 'node:fs';
import { chmod, mkdtemp, open, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { run } from './programs.ts';

/** `call`, tried again with a growing pause, for six seconds in all, while Windows refuses it: another process has the file open. */
export async function retried<T>(call: () => Promise<T>, pause: (ms: number) => Promise<unknown> = sleep): Promise<T> {
  for (let ms = 50; ms <= 3200; ms *= 2) {
    try {
      return await call();
    } catch (error) {
      if (!/^(EPERM|EACCES|EBUSY)$/.test((error as NodeJS.ErrnoException).code ?? '')) throw error;
      await pause(ms);
    }
  }
  return call();
}

export function readText(path: string): Promise<string> {
  return retried(() => readFile(path, 'utf8'));
}

/** Whether two paths are one place: a link is followed where the path is there, and Windows takes no notice of case. */
export function samePath(a: string, b: string): boolean {
  const whole = (path: string) => {
    let real = resolve(path);
    try {
      real = realpathSync.native(real);
    } catch {
      // one that is not there is compared by its name
    }
    return process.platform === 'win32' ? real.toLowerCase() : real;
  };
  return whole(a) === whole(b);
}

/** `path` holds `text` whole or what it held before: written beside it, then renamed into place. */
export async function writeWhole(path: string, text: string): Promise<void> {
  const beside = `${path}.${randomBytes(4).toString('hex')}.tmp`;
  try {
    await writeFile(beside, text, { flag: 'wx' });
    await retried(() => rename(beside, path));
  } finally {
    await rm(beside, { force: true });
  }
}

/** Adds `line` and its LF in one write, so that lines of several programs never mix. */
export async function appendLine(path: string, line: string): Promise<void> {
  if (line.includes('\n')) throw new Error('one line at a time: the text holds a line break');
  const bytes = Buffer.from(`${line}\n`);
  const file = await open(path, 'a');
  try {
    const { bytesWritten } = await file.write(bytes);
    if (bytesWritten !== bytes.length) throw new Error(`only part of a line was added to ${path}`);
  } finally {
    await file.close();
  }
}

// by full path: Git's folders on PATH hold another whoami, and these two decide who may read a key
async function system32(name: string, args: string[]): Promise<string> {
  const ran = await run(join(process.env.SystemRoot!, 'System32', name), args);
  if (ran.code !== 0) throw new Error(`${name} ended with ${ran.code}: ${ran.stderr || ran.stdout}`);
  return ran.stdout;
}

/**
 * `writeWhole` for a file its user alone may read, from before its first byte. Windows takes no notice of a mode, so the file is
 * made in a folder of its own that only the user has entries for, keeps those entries as its own, and is then moved into place.
 */
export async function writePrivate(path: string, text: string): Promise<void> {
  const folder = await mkdtemp(`${resolve(path)}.`);
  const inside = join(folder, 'private');
  try {
    if (process.platform === 'win32') {
      const sid = /S-1-[0-9-]+/.exec(await system32('whoami.exe', ['/user', '/fo', 'csv', '/nh']))?.[0];
      if (!sid) throw new Error('whoami did not name the user');
      await system32('icacls.exe', [folder, '/inheritance:r', '/grant:r', `*${sid}:(OI)(CI)F`]);
      await writeFile(inside, text, { flag: 'wx' });
      await system32('icacls.exe', [inside, '/inheritance:d']);
    } else {
      await writeFile(inside, text, { flag: 'wx', mode: 0o600 });
      await chmod(inside, 0o600);
    }
    await retried(() => rename(inside, path));
  } finally {
    await rm(folder, { recursive: true, force: true });
  }
}
