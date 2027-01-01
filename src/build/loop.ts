// referent: apex lib/apex/execute/run.py (Run.execute, run_jobs, judge, executor, merge, review_pass, review, close_review,
// fall_back, record_end, finish): the build loop, rewritten. Differs: a question goes to the caller and the run waits for it;
// a driver that is cut runs the same path again, over what the journal and the records of the workers hold.
import { createHash } from 'node:crypto';
import { basename, dirname, join } from 'node:path';
import { mkdir, readdir } from 'node:fs/promises';
import { HostError, type Host, type Session } from '../orca/host.ts';
import type { GitHub } from '../github/github.ts';
import { readText, writeWhole } from '../system/files.ts';
import { admit as search, type Admission } from './admit.ts';
import { realGit, type Git } from './git.ts';
import type { Snapshot } from './guard.ts';
import { promptWriter, type Job as Text } from './prompt.ts';
import { openRun, type RunFiles, type RunState } from './runfiles.ts';
import { judging, once, Refused, within, type Command, type Entry, type Json } from './steps.ts';
import { workers, type Worker } from './workers.ts';
import { takeUpWorktree } from './worktrees.ts';

const POLL_MS = 5000;
const READ_ONLY = ['reviewer', 'security-reviewer', 'review-verifier'];
const READ = /^(done|reviewed|verdicts) /;

export interface Tools {
  host: Host;
  /** `apex` of the driver's own version folder */
  command: Command;
  github: GitHub;
  now?: () => number;
  sleep?: (ms: number) => Promise<unknown>;
  /** whether somebody asked the thread to stop */
  stopped: () => Promise<boolean>;
  admit?: (cwd: string, base: string, head: string) => Promise<Admission>;
  claudeHome?: string;
  git?: Git;
  /** what a person should hear while the run goes on; one `key` is one thing */
  told?: (note: { key: string; text: string }) => Promise<unknown>;
}

export interface Job {
  /** Apex's folder in .git */
  apex: string;
  /** where the work is */
  repo: string;
  /** where the settings are */
  mainCheckout: string;
  partDir: string;
  branch: string;
  /** an agent of a thread works without the owner's GitHub login, and is given no permission */
  thread: boolean;
  session: Session;
  /** the run that `began` told of, to go on with it */
  run?: string;
  began?: (run: string) => Promise<void>;
  /** the answer to what an `asking` result asked */
  answer?: { worker: string; text: string };
  /** the file of findings to repair, in place of the tasks */
  findings?: string;
  /** a text of the caller that every worker gets */
  always?: string;
}

export type Result =
  | { kind: 'done' | 'needs-owner' | 'failed'; run: string; why: string }
  | { kind: 'stopped'; run: string; why: string }
  | { kind: 'asking'; run: string; worker: string; who: { unit: string; role: string }; question: string; since: string };

type Asking = Omit<Extract<Result, { kind: 'asking' }>, 'run'>;

/** The end of a run, with its reason. */
class End extends Error {
  status: 'needs-owner' | 'failed';
  constructor(status: End['status'], why: string) {
    super(why);
    this.status = status;
  }
}

/** The run waits: for an answer, or until it is started again after a stop. */
class Waits extends Error {
  asking?: Asking;
  constructor(asking?: Asking) {
    super(asking ? asking.question : 'stopped');
    this.asking = asking;
  }
}

/** An agent to start and judge. `judge` is false to start it again, with what it left on the job. */
interface Task {
  unit: string;
  role: string;
  model: string;
  agent: string;
  brief: string;
  head: string;
  seat?: string;
  note?: string;
  previous?: Text['previous'];
  branch?: string;
  judge: (line: string, rec: Worker) => Promise<boolean>;
}

/** A seat whose review was discarded for what it left: never judged, also by a later driver. */
type Seat = Worker & { discarded?: string };

const retold = (left: string) => `\nYour last attempt left changes in its worktree (${left}) and its review was discarded. You read and write nothing but your report.`;

/** `state.json` has these beside what runfiles.ts names. */
type State = RunState & {
  qa?: Record<string, { q: string; a: string }[]>;
  snaps?: Record<string, Snapshot | 'ok'>;
  close_before?: string;
  posted?: boolean;
  owed?: string[];
};

/** A path of this computer taken out, in the forms Windows, git and Git Bash write it. */
function withoutPaths(why: string, paths: (string | null | undefined)[]): string {
  let out = why.split(/\s+/).join(' ').trim();
  const long = [...new Set(paths.filter((path): path is string => !!path))].sort((a, b) => b.length - a.length);
  for (const path of long) {
    const [first = '', ...rest] = path.replace(/[\\/]+$/, '').split(/[\\/]+/);
    const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const drive = first.endsWith(':');
    const head = drive ? `(?:${first}|[\\\\/]${first[0]})` : escape(first);
    const pattern = [head, ...rest.map(escape)].join('[\\\\/]+');
    out = out.replace(new RegExp(`(?<![\\w.~-])${pattern}(?![\\w-])`, drive ? 'gi' : 'g'), () => rest.at(-1) ?? '');
  }
  return out;
}

export function loop({
  host, command, github, now = Date.now, sleep = (ms: number) => new Promise((done) => setTimeout(done, ms)), stopped,
  admit = search, claudeHome, git = realGit, told = async () => {},
}: Tools) {
  /** The run that has no result yet of this part, branch and entry, which a cut before `began` left. */
  async function unfinished(job: Job, review: boolean): Promise<State | undefined> {
    const runs = join(job.apex, 'runs');
    for (const name of (await readdir(runs).catch(() => [] as string[])).sort().reverse()) {
      const state = await readState(runs, name);
      if (state && !state.result && state.part_dir === job.partDir && state.branch === job.branch && (state.args.from === 'close') === review) return state;
    }
    return undefined;
  }

  async function readState(runs: string, name: string): Promise<State | undefined> {
    try {
      return JSON.parse(await readText(join(runs, name, 'state.json'))) as State;
    } catch {
      return undefined;
    }
  }

  /** The run's files: taken up again, or made from what `apex wave new` prints. */
  async function open(job: Job, review: boolean): Promise<RunFiles> {
    const old = job.run ? await readState(join(job.apex, 'runs'), job.run) : await unfinished(job, review);
    if (job.run && !old) throw new Error(`the run ${job.run} has no state that can be read`);
    if (old) return openRun(job.apex, old);
    const words = ['wave', 'new', '--part-dir', job.partDir, '--branch', job.branch];
    if (review) words.push('--from', 'close');
    else if (job.findings) words.push('--fix', job.findings);
    if (await stopped()) throw new Waits();
    const gone = await host.missing();
    if (gone) throw new HostError('down', gone);
    const got =await once(command, words, join(job.apex, 'new'), (ended) => within(words, now(), ended, { now, sleep }));
    const reason = String(got.result?.reason ?? got.result?.why ??(got.stderr.trim() || got.stdout.trim())).slice(-600);
    const failed = `apex wave new exited ${got.code}: ${reason}`;
    // it answered that it will not: the next driver would hear the same. 77 is a check that ran out of time: it may not then
    if (got.code && got.code !== 77 && reason) throw new End('needs-owner', failed);
    if (got.code !== 0 || !got.result) throw new Error(failed);
    const args = got.result as Json;
    return openRun(job.apex, { run: args.run, branch: job.branch, part_dir: job.partDir, args, flags: {} });
  }

  /** One entry over one run: what `work` returns is why it ended well. */
  async function drive(job: Job, review: boolean, work: (run: Run) => Promise<string>): Promise<Result> {
    let files: RunFiles;
    try {
      files = await open(job, review);
    } catch (error) {
      // there is no run yet to keep the end in
      if (error instanceof Waits) return { kind: 'stopped', run: '', why: 'stopped' };
      if (error instanceof End || error instanceof Refused) return { kind: error.status, run: '', why: withoutPaths(error.message, [job.repo, job.mainCheckout, job.partDir]) };
      throw error;
    }
    const state = files.state as State;
    try {
      const id = state.run;
      await job.began?.(id);
      const ended = () => ({ kind: state.result!.status as 'done', run: id, why: state.result!.why });
      if (state.result && (!review || state.posted || state.result.status !== 'done')) return ended();
      state.orca_run = job.session.orca_run;
      state.terminal = job.session.terminal;
      state.state = state.result ? 'done' : 'active';
      await files.save();
      const run = context(job, files);
      try {
        const why = await work(run);
        if (!review) await run.finish('done', why);
      } catch (error) {
        if (error instanceof Waits) {
          state.state = 'needs-owner';
          await files.save();
          return error.asking ? { ...error.asking, run: id } : { kind: 'stopped', run: id, why: 'stopped' };
        }
        const faults = error instanceof HostError && error.kind === 'refused';
        if (!(error instanceof End || error instanceof Refused || faults)) throw error;
        await run.finish(error instanceof End || error instanceof Refused ? error.status : 'failed', error.message);
      }
      return ended();
    } finally {
      files.close();
    }
  }

  type Run = ReturnType<typeof context>;

  /** What one run works with. */
  function context(job: Job, files: RunFiles) {
    const state = files.state as State;
    const args = state.args as Json;
    const folder = files.folder;
    const save = files.save;
    const life = workers({
      host, session: () => job.session, records: state.workers, save, folder, run: state.run, now, sleep,
      permissions: job.thread ? 'deny' : 'owner',
    });
    const write = promptWriter({ words: host.words, always: job.always });
    const all = () => Object.values(state.workers) as Worker[];
    /** each limit is looked at many times and told once */
    const heard = new Set<string>();
    async function tell(key: string, what: string): Promise<void> {
      if (heard.has(key)) return;
      heard.add(key);
      const rec = state.workers[key.split(' ')[1]!] as Worker;
      await told({ key: `${state.run} ${key}`, text: `${rec.unit} (${rec.role}) ${what}` });
    }
    /** how often each unit was launched on the path so far */
    const launched: Record<string, number> = {};
    let groups = 0;
    const self = { head: args.base as string, base: undefined as string | undefined };

    async function stopAll(): Promise<void> {
      for (const [key, rec] of Object.entries(state.workers as Record<string, Worker>)) {
        if (!rec.outcome) await life.stop(key);
      }
    }

    const judge = judging({
      command, folder, checkout: job.repo, endMerge: git.endMerge, journal: state.steps as Entry[], save, now, sleep,
      // the step is let to end: on Windows only its first program could be ended
      meanwhile: async () => {
        if (await stopped()) await stopAll();
      },
    });
    const ask = async (words: string[]) => {
      if (await stopped()) {
        await stopAll();
        throw new Waits();
      }
      return judge.step(words);
    };
    /** every `wave` command but `findings` names the part */
    const called = (verb: string, ...words: string[]) => ['wave', verb, ...(verb === 'findings' ? [] : ['--part-dir', job.partDir]), '--run', state.run, ...words];
    const wave = (verb: string, ...words: string[]) => ask(called(verb, ...words));

    /** The worker of the next launch of `task`: the one the state holds, or a new one in a worktree of its own. */
    async function launch(task: Task): Promise<string> {
      const { unit, role, seat } = task;
      let attempt = (launched[unit] ?? 0) + 1;
      let known: Seat | undefined;
      // a worker that a stop ended or whose review was discarded is not judged: the next one does its task
      while ((known = state.workers[`${unit}/${attempt}`] as Seat | undefined) && (known.outcome?.kind === 'stopped' || known.discarded)) {
        if (known.discarded) task.note = retold(known.discarded);
        attempt++;
      }
      launched[unit] = attempt;
      const { agent, model } = seat === 'council' && state.fallback ? { agent: 'claude', model: state.fallback.model } : task;
      const want = { unit, role, attempt, agent, model, title: `${basename(job.partDir)} ${unit} (${role}${attempt > 1 ? `, #${attempt}` : ''})`, stopAtLimit: seat === 'council' };
      if (known) return life.start({ ...want, worktree: known.worktree, brief: known.brief });

      const suffix = attempt > 1 ? `-a${attempt}` : '';
      const branch = `apex-wt/${state.run}-${unit}${suffix}`;
      const name = `${basename(job.partDir).split('-')[0]}-${unit}${suffix}`;
      let record = state.worktrees.find((w) => w.unit === unit && w.attempt === attempt);
      // cut while it was made
      if (record && !record.path && !(await takeUpWorktree(git, host, job.repo, record))) {
        state.worktrees.splice(state.worktrees.indexOf(record), 1);
      }
      if (!record?.path) {
        record = await git.makeWorktree(host, state.worktrees, save, {
          repoCheckout: job.repo, name, base: task.head, branch, role, unit,
          attempt, comment: `${role}, ${agent}, ${model}`, ...(job.repo === job.mainCheckout ? {} : { parent: job.repo }),
        });
      }
      const worktree = record.path!;
      await git.prepareWorktree({ mainCheckout: job.mainCheckout, worktree, role, run: state.run, unit, thread: job.thread, claudeHome });
      const brief = await write(folder, {
        unit, role, attempt, brief: task.brief, base: task.head, note: task.note, branch: !READ_ONLY.includes(role),
        previous: task.previous, answers: state.qa?.[unit],
      });
      return life.start({ ...want, worktree, brief });
    }

    /** Starts and judges `tasks`, at most `width` at once. */
    async function group(tasks: Task[], width = args.cap as number): Promise<void> {
      // one snapshot of the shared git setup for each group, kept so that a cut does not take a changed one as the start
      const n = `${++groups}`;
      const snaps = (state.snaps ??= {});
      if (!snaps[n]) {
        snaps[n] = await git.snapshot(job.repo, `refs/heads/${job.branch}`, ['refs/heads/main', 'refs/heads/master', 'refs/remotes/origin/HEAD']);
        await save();
      }
      const queue = [...tasks];
      const active: { task: Task; key: string }[] = [];
      let asking: Asking | undefined;
      while (queue.length || active.length) {
        if (await stopped()) {
          await stopAll();
          throw new Waits();
        }
        while (queue.length && active.length < width) {
          const task = queue.shift()!;
          active.push({ task, key: await launch(task) });
        }
        let moved = false;
        for (const item of [...active]) {
          const got = await life.look(item.key);
          if (got.kind === 'working') {
            const { dispatch } = state.workers[item.key] as Worker;
            if (got.quiet) await tell(`quiet ${item.key} ${dispatch}`, `has shown no activity for ${got.quiet} minutes`);
            if (got.waits) await tell(`waits ${item.key} ${got.waits.until}`, `waits until ${got.waits.until}: ${got.waits.why}`);
            continue;
          }
          if (got.kind === 'stuck') throw new End('needs-owner', got.why);
          moved = true;
          active.splice(active.indexOf(item), 1);
          const { task, key } = item;
          const rec = state.workers[key] as Worker;
          if (got.kind === 'asking') {
            asking ??= { kind: 'asking', worker: key, who: got.who, question: got.question, since: got.since };
            await tell(`asks ${key} ${got.since}`, `asks: ${got.question}`);
            continue;
          }
          const line = got.kind === 'done' ? got.line : `failed: ${got.kind === 'failed' ? got.why : 'stopped'}`;
          if (snaps[n] !== 'ok' && got.kind === 'done' && READ_ONLY.includes(task.role)) {
            const left = await git.stray(rec.worktree, task.head);
            if (left.length) {
              if (launched[task.unit]! > 1) throw new End('needs-owner', `${task.unit}, a read-only seat, left changes in its worktree: ${left.slice(0, 5).join(', ')}`);
              (rec as Seat).discarded = left.slice(0, 5).join(', ');
              task.note = retold((rec as Seat).discarded!);
              await save();
              queue.unshift(task);
              continue;
            }
          }
          if (!(await task.judge(line, rec))) queue.unshift(task);
        }
        if (active.length && !moved) await sleep(POLL_MS);
      }
      const before = snaps[n];
      if (before !== 'ok') {
        const changes = await git.compare(job.repo, before!);
        // the start is kept while the group can go on: after a question, and until a run that ends for a change has ended
        if (changes.length) throw new End('needs-owner', `the shared git setup changed while ${tasks.map((t) => t.unit).join(', ')} ran: ${changes.join('; ')}`);
        if (!asking) {
          snaps[n] = 'ok';
          await save();
        }
      }
      if (asking) throw new Waits(asking);
    }

    /** A round for a failure: the run ends when they are used up. */
    async function spend(why: string, mechanical = false): Promise<void> {
      const short = why.split(/\s+/).join(' ').slice(0, 400);
      // free text goes in a file; named by its text, so that a driver that goes on asks with the same words
      const file = join(folder, 'why', `${createHash('sha1').update(short).digest('hex').slice(0, 12)}.txt`);
      await mkdir(dirname(file), { recursive: true });
      await writeWhole(file, short);
      const { code, result } = await wave('fix', '--why-file', file, ...(mechanical ? ['--mechanical'] : []));
      if (code === 0 && result.ok === true) return;
      const limit = mechanical ? 'mechanical limit exhausted' : 'rounds exhausted';
      throw new End(mechanical || args.from === 'close' ? 'needs-owner' : 'failed', `${limit} (${result.rounds}): ${short.slice(0, 200)}`);
    }

    /** A worker whose reply is an executor's report, on a branch of its own. */
    function executor(unit: string, model: string, brief: string, head: string): Task {
      const task: Task = {
        unit, role: 'executor', model, agent: args.agents.executor, brief, head,
        judge: async (line, rec) => {
          const { result } = await wave('report', '--unit', unit, '--line', line);
          if (result.next === 'merge') {
            task.branch = result.branch;
            return true;
          }
          if (result.next === 'relaunch') {
            task.note = result.note ?? '';
            return false;
          }
          if (result.next === 'retry') {
            await spend(String(result.why));
            Object.assign(task, { previous: { report: result.last ?? {}, kept: rec.report ?? undefined }, note: '' });
            return false;
          }
          if (result.next === 'owner') throw new End('needs-owner', result.why || 'the executor asked a question');
          throw new End('failed', result.why || `${unit} returned nothing usable`);
        },
      };
      return task;
    }

    /** `wave merge` until it is ok: a conflict goes to a resolver, a red check to a fixer, whose branch is merged next. */
    async function merge(branches: string[], { final = false, findings = [] as string[], update = false } = {}): Promise<Json> {
      let pending = branches;
      let keep = findings;
      for (;;) {
        const words = [
          ...(pending.length ? ['--branches', ...pending] : []), ...(update && !pending.length ? ['--update'] : []),
          ...(keep.length ? ['--findings', keep.join(',')] : []), ...(final ? ['--final'] : []),
        ];
        update = false;
        const whole = ['wave', 'merge', '--part-dir', job.partDir, '--run', state.run, ...words];
        if (!judge.known(whole)) await admitted(pending);
        const { result } = await ask(whole);
        if (result.head) self.head = result.head;
        if (result.base) self.base = result.base;
        if (result.ok === true) return result;
        if (result.lost) throw new Error(`${result.why}: GitHub gave no answer`);
        if (result.next === 'owner') throw new End('needs-owner', result.why || 'the merge failed and says why in no field');
        if (result.next !== 'fix' && result.next !== 'resolve') throw new End('failed', `wave merge was not ok and said so in no field: ${result.why}`);
        const check = result.findings_check;
        // a conflict or a red check is mechanical: only commits that the findings check refused spend a review round
        await spend(String(result.why), check?.ok !== false);
        const fixer = executor(result.unit, args.models.fixer, result.brief, self.head);
        await group([fixer]);
        if (result.next === 'resolve') {
          pending = [fixer.branch!, ...(result.remaining ?? [])];
          keep = [];
        } else {
          pending = [fixer.branch!];
          keep = check?.ok === false ? keep : [];
        }
      }
    }

    /** Nothing enters the branch that is pushed before its commits were searched for secrets. */
    async function admitted(branches: string[]): Promise<void> {
      for (const branch of branches) {
        // one that is gone was merged before a cut: the merge says so
        if (!(await git.resolves(job.repo, `refs/heads/${branch}`))) continue;
        const got = await admit(job.repo, self.head, `refs/heads/${branch}`);
        if (!got.admitted) throw new End('needs-owner', `${branch} is not merged: ${got.reason}`);
      }
    }

    async function build(): Promise<string> {
      self.head = args.base;
      if (args.fix) {
        const ids = args.fix.findings.map((f: Json) => f.id);
        const fixer = executor('fix', args.models.fixer, args.fix.brief, self.head);
        await group([fixer]);
        const merged = await merge([fixer.branch!], { final: true, findings: ids });
        const left = merged.findings_check?.open ?? [];
        if (left.length) throw new End('needs-owner', `the gate passed, and the fixer left findings unchanged, ${left.join(', ')}: ${merged.findings_check.why}`);
      } else {
        const done = new Set<string>(args.done);
        const todo = (args.waves as Json[]).filter((w) => w.tasks.some((t: Json) => !done.has(t.id)));
        if (!todo.length) throw new End('needs-owner', 'every task of the part is already on the phase branch: nothing to build');
        if (args.base_fix) {
          await spend(args.base_fix.why, true);
          const fixer = executor(args.base_fix.unit, args.models.fixer, args.base_fix.brief, self.head);
          await group([fixer]);
          await merge([fixer.branch!]);
        }
        await merge([], { update: true });
        for (const [i, w] of todo.entries()) {
          state.step = `wave ${w.n}`;
          const tasks = (w.tasks as Json[]).filter((t) => !done.has(t.id)).map((t) => executor(t.id, args.models.executor[t.id], t.brief, self.head));
          await group(tasks, w.serial ? 1 : undefined);
          await merge(tasks.map((t) => t.branch!), { final: i === todo.length - 1 });
          files.note(`wave ${w.n} merged, head ${self.head.slice(0, 8)}`);
        }
      }
      return `the gate passed on ${self.head.slice(0, 8)}`;
    }

    /** Starts the seats of `items` and returns each one's last line, by unit. */
    async function seats(items: Json[], owed: boolean): Promise<Record<string, string>> {
      const lines: Record<string, string> = {};
      const models: Json = {
        reviewer: args.models.reviewer, 'security-reviewer': args.models.security_reviewer, 'review-verifier': args.models.review_verifier,
        council: args.models.council ?? args.models.reviewer,
      };
      await group(items.map((item) => {
        const seat: string = item.seat ?? item.role;
        // a Haiku seat never counts toward a council, so a parcel that owes one raises it
        const model = owed && seat !== 'review-verifier' && models[seat] === 'haiku' ? 'opus' : models[seat];
        const task: Task = {
          unit: item.unit, role: item.role, model, agent: args.agents[seat], brief: item.brief, head: self.head, seat: item.seat,
          note: item.note ?? '',
          judge: async (line, rec) => {
            if (item.seat === 'council' && !READ.test(line)) {
              if (rec.agent === 'claude') {
                if (state.fallback) throw new End('failed', `the council seat ${item.unit} ended again on Claude ${state.fallback.model}: ${line.slice(0, 200)}`);
              } else {
                if (!state.fallback) {
                  const other = args.models.reviewer === 'opus' ? 'sonnet' : 'opus';
                  const why = `the council seat could not run (${rec.agent}, ${rec.model}): Claude ${other} stands in beside the reviewer, ${line.slice(0, 200)}`;
                  state.fallback = { model: other, why };
                  await save();
                }
                return false;
              }
            }
            lines[item.unit] = line;
            return true;
          },
        };
        return task;
      }));
      return lines;
    }

    /** One review of `from..head`: what asks for a fixer, or nothing when nothing is left to fix. */
    async function reviewPass(from: string): Promise<Json | undefined> {
      const { code, result } = await wave('review', '--from', from, '--to', self.head);
      if (code !== 0) throw new End('failed', `wave review exited ${code}: ${JSON.stringify(result)}`);
      if (!result.reviewers.length) return undefined;
      const owed = ['high', 'critical'].includes(result.parcel?.severity);
      const units = result.reviewers as Json[];
      let lines = await seats(units, owed);
      let verifier: string | undefined;
      for (;;) {
        const said = units.map((x) => (lines[x.unit]?.startsWith('-') ? ` ${lines[x.unit]}` : lines[x.unit] || 'no reply'));
        const { result: found } = await wave('findings', ...(verifier ? ['--verdicts', lines[verifier] || 'no reply'] : ['--report', ...said]));
        if (found.next === 'verify') {
          verifier = found.unit;
          lines = { ...lines, ...(await seats([{ role: 'review-verifier', unit: verifier, brief: found.brief }], owed)) };
        } else if (found.next === 'relaunch') lines = { ...lines, ...(await seats(found.relaunch, owed)) };
        else if (found.next === 'fix') return found;
        else if (found.next === 'done') {
          state.owed = [...new Set([...(state.owed ?? []), ...(found.record ?? []).filter((r: Json) => r.severity === 'blocker' && r.disposition === 'consider').map((r: Json) => r.id as string)])];
          return undefined;
        } else throw new End(found.next === 'owner' ? 'needs-owner' : 'failed', String(found.why));
      }
    }

    /** The review from the default branch taken in to the posted record. */
    async function review(): Promise<string> {
      // saved before the update: a driver that goes on starts with HEAD already past it
      const before = (state.close_before ??= await git.head(job.repo));
      if (!before) throw new End('failed', 'git rev-parse HEAD failed');
      await save();
      self.head = before;
      await merge([], { update: true });
      // the merged head is gated before the review, so that the seats read what a fix of it changes
      if (self.head !== before) await merge([], { final: true });
      // given by each merge of a closing run, which knows `project.default_branch`: a resolver or a fixer brings the default
      // branch in without saying where the review then starts
      const startAt = async () => {
        if (self.base && self.base !== args.base) {
          args.base = self.base;
          await save();
        }
        return args.base as string;
      };
      let start = await startAt();
      let from = start;
      for (;;) {
        state.step = 'review';
        const fix = await reviewPass(from);
        if (!fix) break;
        await spend(fix.why);
        const was = self.head;
        const fixer = executor(fix.unit, args.models.fixer, fix.brief, fix.head);
        await group([fixer]);
        await merge([fixer.branch!], { final: true, findings: fix.ids });
        const next = await startAt();
        from = next === start ? was : next;
        start = next;
      }
      const why = `the closing review passed on ${self.head.slice(0, 8)}${state.owed?.length ? `; the record cannot pass without the owner: ${state.owed.join(', ')}` : ''}`;
      // `wave close --reuse` takes only a run that says it is done
      await finish('done', why);
      const pr = await github.openPullRequest(job.branch);
      const { code, result } = await judge.step(['wave', 'close', '--phase', job.partDir, '--reuse', '--no-arm', ...(pr ? ['--pr', `${pr.number}`] : [])]);
      state.posted = true;
      // with no pull request `wave close` posts nothing and still exits 0
      const unposted = code !== 0 ? String(result.text).trim().split('\n').slice(-3).join('; ') : pr ? '' : `no pull request of ${job.branch} is open`;
      if (unposted) await finish('needs-owner', `the record was not posted: ${unposted}`);
      await save();
      return why;
    }

    /** Releases the workers, removes what is merged and keeps the rest, and writes the result. */
    async function finish(status: 'done' | 'needs-owner' | 'failed', why: string): Promise<void> {
      await stopAll();
      const kept: unknown[] = [];
      const removed: unknown[] = [];
      const paths = [job.repo, job.mainCheckout, job.partDir, ...state.worktrees.map((w) => w.path), ...all().map((w) => w.worktree)];
      // one that could not be released may still be writing in its worktree
      const held = new Set(all().filter((w) => w.dispatch && !w.released).map((w) => w.worktree));
      for (const record of [...state.worktrees]) {
        if (!record.path) continue;
        if (held.has(record.path)) {
          kept.push({ worktree: record.path, branch: record.branch, why: 'its worker could not be released, so it may still be using it' });
          continue;
        }
        // one the host does not remove stays and is named: the run has its result all the same
        const got = await git.removeWorktree(host, record, job.repo).catch((error: unknown) => {
          if (!(error instanceof HostError)) throw error;
          return { removed: false, notes: [error.message] };
        });
        if (got.removed) {
          removed.push({ worktree: record.path, branch: record.branch });
          state.worktrees.splice(state.worktrees.indexOf(record), 1);
        } else kept.push({ worktree: record.path, branch: record.branch, why: got.notes.join('; ') });
      }
      const said = withoutPaths(why, paths);
      state.state = status;
      state.result = { status, why: said, kept, removed, leftover: [] };
      files.note(`run ${state.run} ${status}: ${said}`);
      await save();
    }

    return { build, review, finish, answer: (key: string, text: string) => life.answer(key, text), records: state.workers, state, save };
  }

  /** Gives the answer to the worker that asked, once: after it the worker asks nothing. */
  async function answered(job: Job, run: Run): Promise<void> {
    const rec = job.answer && (run.records[job.answer.worker] as Worker | undefined);
    if (rec?.outcome?.kind !== 'asking') return;
    const { unit } = rec;
    const q = rec.outcome.question;
    const a = job.answer!.text;
    // kept before it is sent, so that a later worker is told it also when this one never gets it
    const kept = ((run.state.qa ??= {})[unit] ??= []);
    if (!kept.some((old) => old.q === q && old.a === a)) kept.push({ q, a });
    await run.save();
    await run.answer(job.answer!.worker, a);
  }

  return {
    /** From the plan, or from findings to repair, to a green gate. */
    build: (job: Job) => drive(job, false, async (run) => {
      await answered(job, run);
      return run.build();
    }),
    /** From a green gate to the posted record. */
    review: (job: Job) => drive(job, true, async (run) => {
      await answered(job, run);
      return run.review();
    }),
  };
}
