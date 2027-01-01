// What the daemon keeps on disk, and the one place that knows where:
//   <home>/requests/
//   <home>/<project>/threads/<id>/thread.json, events.jsonl   kept
//   <home>/<project>/plans/<id>/                              removed when the thread ends
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readdir } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { appendLine, readText, writeWhole } from '../system/files.ts';
import { hold } from '../system/locks.ts';

export function daemonHome(env: NodeJS.ProcessEnv = process.env): string {
  return resolve(env.APEX_DAEMON_HOME || join(homedir(), '.apex-daemon'));
}

export function requestsFolder(home: string): string {
  return join(home, 'requests');
}

function inProject(home: string, main: string, kind: 'threads' | 'plans', id: string): string {
  // the id names a folder, and it comes from outside
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(id)) throw new Error(`not a thread id: ${JSON.stringify(id)}`);
  const path = resolve(main);
  const number = createHash('sha1').update(process.platform === 'win32' ? path.toLowerCase() : path).digest('hex').slice(0, 8);
  return join(home, `${basename(path)}-${number}`, kind, id);
}

export function threadFolder(home: string, main: string, id: string): string {
  return inProject(home, main, 'threads', id);
}

export function planFolder(home: string, main: string, id: string): string {
  return inProject(home, main, 'plans', id);
}

/** The folder of every thread of every project. */
export async function threadFolders(home: string): Promise<string[]> {
  const names = (folder: string) =>
    readdir(folder).catch((error: NodeJS.ErrnoException) => {
      if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return [] as string[];
      throw error;
    });
  const found: string[] = [];
  for (const project of await names(home)) {
    for (const id of await names(join(home, project, 'threads'))) found.push(join(home, project, 'threads', id));
  }
  return found;
}

async function readIfThere(path: string): Promise<string | undefined> {
  try {
    return await readText(path);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return undefined;
    throw error;
  }
}

export interface Thread {
  schema: 1;
  [field: string]: unknown;
}

export async function writeThread(folder: string, fields: Record<string, unknown>): Promise<void> {
  await mkdir(folder, { recursive: true });
  await writeWhole(join(folder, 'thread.json'), `${JSON.stringify({ ...fields, schema: 1 }, null, 1)}\n`);
}

export async function readThread(folder: string): Promise<Thread | undefined> {
  const text = await readIfThere(join(folder, 'thread.json'));
  if (text === undefined) return undefined;
  const thread = JSON.parse(text) as Thread;
  if (thread.schema !== 1) throw new Error(`${folder}: thread.json has the schema ${thread.schema}, not 1`);
  return thread;
}

// referent: marshal-factory packages/db (the events table): the field names.
export interface Event {
  seq: number;
  stream: string;
  stream_version: number;
  type: string;
  version: number;
  source: string;
  idempotency_key: string;
  payload: unknown;
  created_at: string;
}

export type NewEvent = Pick<Event, 'type' | 'version' | 'source' | 'idempotency_key' | 'payload'>;

export async function readEvents(folder: string): Promise<Event[]> {
  const text = (await readIfThere(join(folder, 'events.jsonl'))) ?? '';
  return text.split('\n').filter(Boolean).map((line) => JSON.parse(line) as Event);
}

/** Adds the event, unless one with its key is there: whether it was added. A thread is one stream, so both numbers are one. */
export async function addEvent(folder: string, event: NewEvent): Promise<boolean> {
  await mkdir(folder, { recursive: true });
  // the daemon and the driver of a thread both add to it
  const lock = await hold(join(folder, 'events.lock'), 30_000);
  try {
    const events = await readEvents(folder);
    if (events.some((old) => old.idempotency_key === event.idempotency_key)) return false;
    const seq = events.length + 1;
    const whole: Event = { seq, stream: basename(folder), stream_version: seq, ...event, created_at: new Date().toISOString() };
    await appendLine(join(folder, 'events.jsonl'), JSON.stringify(whole));
    return true;
  } finally {
    lock.close();
  }
}

/** What a person is told about a thread; `apex daemon status` shows the last one. A `key` that was told is not told again. */
export const tell = (folder: string, text: string, key: string = randomUUID()) =>
  addEvent(folder, { type: 'note', version: 1, source: 'apex', idempotency_key: key, payload: { text } });
