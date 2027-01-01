// `apex factory build <folder>`: a thread from a plan made by hand.
import { randomBytes } from 'node:crypto';
import { existsSync } from 'node:fs';
import { cp } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { apexFolder } from '../core/apex-folder.ts';
import { submit } from '../daemon/requests.ts';
import { daemonHome, planFolder } from '../daemon/store.ts';
import { startDaemon } from './daemon.ts';

export interface Options {
  cwd?: string;
  /** what keeps the daemon from running, or nothing */
  start?: () => Promise<string | undefined>;
}

export async function factory(args: string[], { cwd = process.cwd(), start = () => startDaemon() }: Options = {}): Promise<number> {
  const fail = (code: number, why: string) => {
    process.stderr.write(`apex factory: ${why}\n`);
    return code;
  };
  const [verb, folder, ...rest] = args;
  if (verb !== 'build' || !folder || rest.length) return fail(2, 'usage: apex factory build <folder with plan.md>');
  const source = resolve(cwd, folder);
  if (!existsSync(join(source, 'plan.md'))) return fail(2, `no plan.md in ${source}`);
  // it throws outside a repository and in one with no main checkout
  const found = await apexFolder(cwd).catch((error: Error) => error);
  if (found instanceof Error) return fail(2, found.message);
  const { main } = found;
  const problem = await start();
  if (problem) return fail(1, problem);
  // it names a folder and a branch; the number first, so that no two threads share the start of a name
  const name = basename(source).replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '') || 'plan';
  const thread = `${randomBytes(3).toString('hex')}-${name}`;
  const home = daemonHome();
  await cp(source, planFolder(home, main, thread), { recursive: true });
  await submit(home, { kind: 'build', main, thread, apex: resolve(import.meta.dirname, '../..') });
  process.stdout.write(`thread ${thread}: asked. \`apex daemon status\` shows it.\n`);
  return 0;
}
