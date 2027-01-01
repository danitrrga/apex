// referent: apex lib/apex/execute/run.py (Run.step, replayed, call): the judging commands, one at a time, rewritten. Differs:
// a step is written down before it is done, and what a cut left of it is asked of the run's files.
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readdir, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { readText } from '../system/files.ts';
import { isHeld } from '../system/locks.ts';

/**
 * Starts `apex <words>` apart from the driver, what it prints in the two files; `startWithFiles` in the daemon. What is started
 * holds `lock` from before it does anything to the end of its process.
 */
export type Command = (words: string[], files: { stdout: string; stderr: string; lock?: string }) => Promise<{ pid: number; ended: Promise<number | null> }>;

export type Json = Record<string, any>;

export interface Answer {
  code: number;
  result: Json;
}

export interface Entry {
  words: string[];
  /** the number of the last step file before it */
  after: number;
  /** the briefs that were there before it */
  had: string[];
  at: number;
  /** the rounds used before a `wave fix` */
  rounds?: number;
  /** how often it was ended from outside */
  killed?: number;
  code?: number;
  result?: Json;
}

/** more than the limits that the commands have themselves */
const LIMIT_MS = 2 * 60 * 60 * 1000;
const POLL_MS = 1000;
/** a step that was started has made the file of its lock by now */
const START_MS = 10_000;
/** a step that is ended from outside is asked again so often */
const AGAIN = 3;
const FILES: Record<string, string> = { merge: 'integrate', fix: 'fix-round' };

export interface Judging {
  command: Command;
  /** the run's folder */
  folder: string;
  checkout: string;
  endMerge: (checkout: string) => Promise<void>;
  /** `steps` of state.json */
  journal: Entry[];
  save: () => Promise<void>;
  /** asked while a step runs */
  meanwhile: () => Promise<void>;
  now: () => number;
  sleep: (ms: number) => Promise<unknown>;
}

async function names(folder: string): Promise<string[]> {
  return readdir(folder).catch((error: NodeJS.ErrnoException) => {
    if (error.code === 'ENOENT') return [];
    throw error;
  });
}

/** The last line of the output that is one JSON object. */
function lastObject(text: string): Json | undefined {
  for (const line of text.trim().split('\n').reverse()) {
    try {
      const found: unknown = JSON.parse(line);
      if (found && typeof found === 'object' && !Array.isArray(found)) return found as Json;
    } catch {
      // not the line of the result
    }
  }
  return undefined;
}

/** One command from its start to its end, outside the journal: what it printed and its exit code. */
export async function once(
  command: Command, words: string[], folder: string,
  wait: (ended: Promise<number | null>) => Promise<number | null> = (ended) => ended,
): Promise<{ code: number | null; stdout: string; stderr: string; result?: Json }> {
  await mkdir(folder, { recursive: true });
  // of its own: two threads of a repository may ask at the same moment
  const own = await mkdtemp(join(folder, 'once-'));
  try {
    const files = { stdout: join(own, 'out'), stderr: join(own, 'err') };
    const code = await wait((await command(words, files)).ended);
    const stdout = await readText(files.stdout);
    return { code, stdout, stderr: await readText(files.stderr), result: lastObject(stdout) };
  } finally {
    await rm(own, { recursive: true, force: true, maxRetries: 10 });
  }
}

/** Asks `running` until it says no, and `meanwhile` between: a command of `words` that started at `at` has two hours. */
async function waitFor(words: string[], at: number, running: () => Promise<boolean>, now: () => number, meanwhile?: () => Promise<void>): Promise<void> {
  while (await running()) {
    // not a fault of the driver, which would try it again for ever with nobody told
    if (now() - at > LIMIT_MS) throw new Refused(`apex ${words.join(' ')} did not end within two hours`, 'needs-owner');
    await meanwhile?.();
  }
}

/** `work`, which is the command of `words`, waited for as `waitFor` does. */
export async function within<T>(words: string[], at: number, work: Promise<T>, { now, sleep, meanwhile }: Pick<Judging, 'now' | 'sleep'> & { meanwhile?: () => Promise<void> }): Promise<T> {
  let done = false;
  const over = work.finally(() => void (done = true));
  // one that fails after the limit has nobody left to tell
  over.catch(() => {});
  await waitFor(words, at, async () => {
    await Promise.race([over, sleep(0)]);
    if (done) return false;
    await Promise.race([over, sleep(POLL_MS)]);
    return !done;
  }, now, meanwhile);
  return over;
}

/**
 * Whether the step file holds the result of a call of `words`: the values of its options are the ones of the file's arguments,
 * and of an option `--x-file` the text of the file is the argument `x`.
 */
async function sameCall(args: Json, words: string[]): Promise<boolean> {
  for (const [i, word] of words.entries()) {
    if (!word.startsWith('--') || word === '--part-dir' || word === '--run') continue;
    const end = words.findIndex((next, n) => n > i && next.startsWith('--'));
    const values = words.slice(i + 1, end < 0 ? undefined : end);
    const file = word.endsWith('-file');
    const have = args[word.slice(2, file ? -'-file'.length : undefined)];
    const want = file ? await readText(values[0]!) : values.join(',');
    if (!(values.length ? String(have) === want : have === true)) return false;
  }
  return true;
}

export function judging({ command, folder, checkout, endMerge, journal, save, meanwhile, now, sleep }: Judging) {
  const taken = new Set<Entry>();
  let cursor = 0;

  const numbered = async () =>
    (await names(folder)).map((name) => ({ name, n: Number(/^(\d+)-/.exec(name)?.[1] ?? 0) })).filter((file) => file.n).sort((a, b) => b.n - a.n);
  const briefs = () => names(join(folder, 'briefs'));

  /** A wave's reports are made in the order its workers end, and are asked again in the order of the plan: never past a merge. */
  function find(words: string[]): Entry | undefined {
    while (cursor < journal.length && taken.has(journal[cursor]!)) cursor++;
    for (const entry of journal.slice(cursor)) {
      if (!taken.has(entry) && JSON.stringify(entry.words) === JSON.stringify(words)) return entry;
      if (entry.words[1] === 'merge') return undefined;
    }
    return undefined;
  }

  async function rounds(part: string): Promise<number> {
    const got = await once(command, ['rounds', part], join(folder, 'out'));
    // with no audit file the command fails: nothing was used
    return Number(/(\d+)\/\d+/.exec(got.stdout)?.[1] ?? 0);
  }

  const counted = (words: string[]) => words[1] === 'fix' && !words.includes('--mechanical');
  const partOf = (words: string[]) => words[words.indexOf('--part-dir') + 1]!;

  async function written(entry: Entry): Promise<Answer | undefined> {
    const verb = entry.words[1]!;
    const step = FILES[verb] ?? verb;
    for (const { name, n } of await numbered()) {
      if (n <= entry.after) break;
      if (!name.endsWith(`-${step}.json`)) continue;
      try {
        const found = JSON.parse(await readText(join(folder, name)));
        if (!found.result.lost && (await sameCall(found.args, entry.words))) return { code: found.exit, result: found.result };
      } catch {
        // half written: no result
      }
    }
    return undefined;
  }

  const lockFile = (entry: Entry) => join(folder, 'out', `${journal.indexOf(entry)}.lock`);

  /** A step that was started goes on without its driver: its lock says whether it runs. No file yet: it may be on its way. */
  async function outlasted(entry: Entry): Promise<void> {
    const lock = lockFile(entry);
    for (const since = now(); !existsSync(lock) && now() - since < START_MS;) await sleep(POLL_MS);
    await waitFor(entry.words, entry.at, async () => isHeld(lock, 0) === true && (await sleep(POLL_MS), true), now, meanwhile);
  }

  /** What a cut leaves of a step that has no result, so that it can be asked again. */
  async function putRight(entry: Entry): Promise<Answer | undefined> {
    await endMerge(checkout);
    for (const name of await briefs()) {
      if (!entry.had.includes(name)) await rm(join(folder, 'briefs', name), { force: true });
    }
    // `wave fix` spends its round before it writes its file
    if (entry.rounds !== undefined && (await rounds(partOf(entry.words))) === entry.rounds + 1) {
      return { code: 0, result: { ok: true, why: await readText(entry.words[entry.words.indexOf('--why-file') + 1]!) } };
    }
    return undefined;
  }

  /** `said`: it was ended from outside, with these last words */
  async function ask(entry: Entry): Promise<Answer | { said: string }> {
    await mkdir(join(folder, 'out'), { recursive: true });
    const at = journal.indexOf(entry);
    const files = { stdout: join(folder, 'out', `${at}.out`), stderr: join(folder, 'out', `${at}.err`), lock: lockFile(entry) };
    // one that an earlier try left would say that this one has ended before it began
    await rm(files.lock, { force: true });
    // the two hours are of this start, not of the first one; saved before it, so that a cut leaves the time
    entry.at = now();
    await save();
    const { ended } = await command(entry.words, files);
    const code = await within(entry.words, entry.at, ended, { now, sleep, meanwhile });
    const stdout = await readText(files.stdout);
    // `wave close` prints lines and no JSON
    const result = entry.words[1] === 'close' ? { text: stdout } : lastObject(stdout);
    if (code !== null && result) return { code, result };
    const said = ((await readText(files.stderr)).trim() || stdout.trim()).slice(-300);
    // Windows ends a killed process with 1; a refusal of `apex wave` is 2
    if (code === null || (code === 1 && !result)) return { said };
    throw new Refused(`apex ${entry.words.slice(0, 2).join(' ')} exited ${code} with no result: ${said}`);
  }

  /** One that was ended from outside left what a cut leaves, and is asked again like after one. */
  async function answered(entry: Entry): Promise<Answer> {
    for (;;) {
      const got = await ask(entry);
      if ('result' in got) return got;
      entry.killed = (entry.killed ?? 0) + 1;
      await save();
      const left = (await written(entry)) ?? (await putRight(entry));
      if (left) return left;
      if (entry.killed > AGAIN) {
        throw new Refused(`apex ${entry.words.slice(0, 2).join(' ')} was ended from outside ${entry.killed} times with no result: ${got.said}`, 'needs-owner');
      }
    }
  }

  return {
    /** Whether the journal has the result of this call, without taking it. */
    known: (words: string[]) => find(words)?.result !== undefined,

    async step(words: string[]): Promise<Answer> {
      let entry = find(words);
      if (entry?.result) {
        taken.add(entry);
        return { code: entry.code!, result: entry.result };
      }
      let answer: Answer | undefined;
      if (entry) {
        await outlasted(entry);
        answer = (await written(entry)) ?? (await putRight(entry));
      } else {
        const last = (await numbered())[0]?.n ?? 0;
        entry = { words, after: last, had: await briefs(), at: now(), ...(counted(words) ? { rounds: await rounds(partOf(words)) } : {}) };
        journal.push(entry);
        await save();
      }
      answer ??= await answered(entry);
      taken.add(entry);
      // GitHub gave no answer: the same call is made again
      if (answer.result.lost) journal.splice(journal.indexOf(entry), 1);
      else Object.assign(entry, { code: answer.code, result: answer.result });
      await save();
      return answer;
    },
  };
}

/** A command that gave no result: nothing the loop can go on with. */
export class Refused extends Error {
  status: 'needs-owner' | 'failed';
  constructor(why: string, status: Refused['status'] = 'failed') {
    super(why);
    this.status = status;
  }
}
