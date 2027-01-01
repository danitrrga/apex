// What a command asks of the daemon: one file for each request. The file's name is the key of the event it becomes, and the
// event is written first, then the file goes, so that a cut neither loses nor doubles a request.
import { randomUUID } from 'node:crypto';
import { mkdir, readdir, rename, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { readText, writeWhole } from '../system/files.ts';
import type { Led } from './driver.ts';
import { addEvent, readThread, requestsFolder, threadFolder, writeThread } from './store.ts';

export type Request =
  /** `apex`: the version folder that leads the thread to its end */
  | { kind: 'build'; main: string; thread: string; apex: string }
  | { kind: 'stop'; main: string; thread: string }
  /** `file` holds the answer to the question of the thread */
  | { kind: 'answer'; main: string; thread: string; file: string };

export async function submit(home: string, request: Request): Promise<void> {
  const folder = requestsFolder(home);
  await mkdir(folder, { recursive: true });
  // by name they are in the order they were made
  await writeWhole(join(folder, `${String(Date.now()).padStart(15, '0')}-${randomUUID()}.json`), JSON.stringify(request));
}

/** A request that no later try can use. */
class Unusable extends Error {}

/** What can never be used is told from what may work the next time. */
function cannot<T>(work: () => T): T {
  try {
    return work();
  } catch (error) {
    throw new Unusable((error as Error).message);
  }
}

async function record(folder: string, request: Request, key: string, add: typeof addEvent): Promise<void> {
  let payload: object = {};
  if (request.kind === 'answer') {
    payload = {
      text: await readText(request.file).catch((error: Error) => {
        throw new Unusable(error.message);
      }),
    };
  }
  if (!(await readThread(folder))) {
    if (request.kind !== 'build') throw new Unusable(`there is no thread ${request.thread}`);
    const thread: Led = { id: request.thread, main: request.main, apex: request.apex, status: 'queued', runs: {} };
    await writeThread(folder, { ...thread });
  }
  await add(folder, { type: `request.${request.kind}`, version: 1, source: 'request', idempotency_key: key, payload });
}

/** Turns each request into an event of its thread. One that cannot be taken now stays, with the later ones of its thread. */
export async function takeRequests(home: string, add = addEvent): Promise<void> {
  const folder = requestsFolder(home);
  const names = await readdir(folder).catch((error: NodeJS.ErrnoException) => {
    if (error.code === 'ENOENT') return [] as string[];
    throw error;
  });
  const held = new Set<string>();
  for (const name of names.filter((n) => n.endsWith('.json')).sort()) {
    const path = join(folder, name);
    let of: string | undefined;
    try {
      const text = await readText(path);
      const request = cannot(() => JSON.parse(text) as Request);
      of = cannot(() => threadFolder(home, request.main, request.thread));
      // one that overtook it would change what the owner's last word is
      if (held.has(of)) continue;
      await record(of, request, name.slice(0, -'.json'.length), add);
      await rm(path);
    } catch (error) {
      try {
        if (!(error instanceof Unusable)) throw error;
        process.stderr.write(`apex daemon: the request ${name} is put aside: ${error.message}\n`);
        await rename(path, `${path}.bad`);
      } catch (failed) {
        if (of) held.add(of);
        process.stderr.write(`apex daemon: the request ${name} is not taken yet: ${(failed as Error).message}\n`);
      }
    }
  }
}
