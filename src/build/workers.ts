// referent: apex lib/apex/execute/run.py (launch, poll, settle, release, send_on, keep_report): the life of one worker,
// rewritten. Differs: a question ends the worker's turn and no agent waits for it; the caller looks, this module never loops.
import { randomUUID } from 'node:crypto';
import { mkdir, realpath } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { HostError, type Host, type Look, type Question, type Session, type Transcript } from '../orca/host.ts';
import { readText, samePath, writeWhole } from '../system/files.ts';
import { newWorker, type WorkerRecord } from './runfiles.ts';

const LIMIT_S: Record<string, number> = { executor: 90 * 60, reviewer: 60 * 60, 'security-reviewer': 60 * 60, 'review-verifier': 15 * 60 };
/** two idle looks this far apart mean that the turn has ended */
const IDLE_S = 60;
/** the end can be told before the last line is written */
const LINE_S = 15;
/** and while it is being written: a text that has not changed for so long is whole */
const WHOLE_MS = 2000;
const STALL_MIN = 15;
const RELEASE_TRIES = 3;
const RELEASE_PAUSE_MS = 5_000;
const ALONE = 'No one coordinates Run';
const AGO: Record<string, number> = { m: 1, h: 60, d: 1440, mo: 43_200, y: 525_600 };

const END_WITH_IT =
  'Nobody answers a question here. Do not wait and do not decide it yourself: end your turn with this question as your result, ' +
  'in the `question` field of `report.json` with `status` `question`, and the reply line `question <path> commits=<n>`.';
const TAKE_IT_BACK =
  'You were told that nobody coordinates, and you may have decided by yourself. Say what you chose, take it back, and end your ' +
  'turn with the question as your result: the `question` field of `report.json` with `status` `question`, and the reply line ' +
  '`question <path> commits=<n>`.';

export interface Want {
  unit: string;
  role: string;
  attempt: number;
  worktree: string;
  agent: string;
  model: string;
  title: string;
  /** the file with the agent's text */
  brief: string;
  /** a council seat: it is stopped at a usage limit and not waited for */
  stopAtLimit?: boolean;
}

export type Outcome =
  /** `sent`: it was told to take back what it chose alone; `quiet`: minutes with no activity, said once */
  | { kind: 'working'; sent?: 'back'; quiet?: number; waits?: { why: string; until: string } }
  /** it ended its turn with `line`, which a judging step reads */
  | { kind: 'done'; line: string }
  | { kind: 'asking'; who: { unit: string; role: string }; question: string; since: string }
  | { kind: 'failed'; why: string }
  | { kind: 'stopped' }
  /** it could not be released and may still run: nobody starts beside it */
  | { kind: 'stuck'; why: string };

type Chat = 'there' | 'reopened' | 'new';

/** A record of `state.json`: the keys that today's commands read, and what a new driver needs to go on. */
export interface Worker extends WorkerRecord {
  title: string;
  brief: string;
  stopAtLimit: boolean;
  /** the number of its start, saved before the start */
  request: string;
  /** a follow-up that is not yet known to have arrived */
  send?: { subject: string; file: string; request: string };
  /** its ids before the follow-ups */
  earlier: string[];
  /** the message whose reply line was judged last: ids and not counts, since the host drops old messages */
  said?: string;
  outcome?: Outcome;
  /** question id to the number of the reply it got */
  replies: Record<string, string>;
  denied: string[];
  sentBack: boolean;
  /** it was sent back for that at least once, also when it asked as it should after */
  chose?: boolean;
  /** where its last follow-up landed */
  chat?: Chat;
  /** what a question as result has settled: sentences heard, and questions of Orca left without a reply */
  dealt: { heard: string[]; questions: string[] };
  /** when it was last looked at, to stand the clock */
  seen: number;
  /** waited one window more for a line */
  looked: boolean;
  stalled: boolean;
}

export interface Life {
  host: Host;
  session: () => Session;
  /** `workers` of state.json, by `<unit>/<attempt>` */
  records: Record<string, WorkerRecord>;
  save: () => Promise<void>;
  /** the run's folder */
  folder: string;
  run: string;
  /** a permission stays with the owner in a phase */
  permissions?: 'deny' | 'owner';
  now?: () => number;
  sleep?: (ms: number) => Promise<unknown>;
}

/** Whether `real`, which has no link left in it, is the name `want`. */
const isItself = (real: string, want: string) =>
  process.platform === 'win32' ? real.toLowerCase() === want.toLowerCase() : real === want;

export function workers({
  host, session, records, save, folder, run, permissions = 'deny', now = Date.now,
  sleep = (ms: number) => new Promise((done) => setTimeout(done, ms)),
}: Life) {
  /** the workers whose clocks this driver has started */
  const clocked = new Set<string>();
  const seconds = () => now() / 1000;
  const all = () => Object.values(records) as Worker[];

  function get(key: string): Worker {
    const found = records[key] as Worker | undefined;
    if (!found) throw new Error(`no worker ${key}`);
    return found;
  }

  function clocks(rec: Worker): void {
    Object.assign(rec, { started: seconds(), seen: seconds(), idle_since: null, settled_since: null, looked: false });
  }

  /** The report in the folder that the run made for this agent, never through a link: the reply line's path is not used. */
  async function report(rec: Worker): Promise<{ text: string; data: Record<string, unknown> } | undefined> {
    try {
      const want = join(await realpath(rec.worktree), '.apex-agent', run, rec.unit, 'report.json');
      if (!isItself(await realpath(want), want)) return undefined;
      const text = await readText(want);
      return { text, data: Object(JSON.parse(text)) };
    } catch {
      return undefined;
    }
  }

  async function keepReport(rec: Worker): Promise<void> {
    const found = await report(rec);
    if (!found) return;
    const path = join(folder, 'reports', rec.attempt === 1 ? rec.unit : `${rec.unit}.a${rec.attempt}`, 'report.json');
    await mkdir(dirname(path), { recursive: true });
    await writeWhole(path, found.text);
    rec.report = path;
  }

  /** Stops it unless it is settled, and frees its place. `stuck` when the host refuses. */
  async function release(rec: Worker, once = false): Promise<Extract<Outcome, { kind: 'stuck' }> | undefined> {
    if (rec.released || !rec.dispatch) return undefined;
    let why = '';
    for (let tries = 0; tries < RELEASE_TRIES; tries++) {
      if (tries) await sleep(RELEASE_PAUSE_MS);
      try {
        await host.release(rec.dispatch, { once });
        rec.released = true;
        await keepReport(rec);
        await save();
        return undefined;
      } catch (error) {
        if (!(error instanceof HostError && error.kind === 'refused')) throw error;
        why = error.message;
      }
    }
    return { kind: 'stuck', why: `${rec.unit} could not be released and may still be running: ${why}` };
  }

  /** The outcome is saved before the release, so that a cut between them ends the same way. */
  async function finish(rec: Worker, outcome: Outcome, line = '', once = false): Promise<Outcome> {
    rec.outcome = outcome;
    rec.send = undefined;
    rec.line = line || ('why' in outcome ? `failed: ${outcome.why}` : rec.line);
    await save();
    return (await release(rec, once)) ?? outcome;
  }

  const failed = (rec: Worker, why: string) => finish(rec, { kind: 'failed', why });

  /** The agent the host has in this worktree: what a start that was not answered made. */
  async function find(rec: Worker): Promise<string | undefined> {
    return (await host.agents(session())).find((agent) => samePath(agent.workspace, rec.worktree))?.id;
  }

  async function begin(rec: Worker, cut: boolean): Promise<void> {
    let dispatch = cut ? await find(rec) : undefined;
    if (!dispatch) {
      const { request, brief, worktree: workspace, agent, model, title } = rec;
      try {
        dispatch = await host.start(session(), { request, brief, workspace, agent: agent!, model: model!, title });
      } catch (error) {
        if (!(error instanceof HostError)) throw error;
        if (error.kind === 'refused') {
          await failed(rec, `could not be started: ${error.message}`);
          return;
        }
        // something may be left open: the one the host has is taken, else the same number is asked next time
        if (error.kind === 'unsure') dispatch = await find(rec);
        if (!dispatch) throw error;
      }
    }
    rec.dispatch = dispatch;
    clocks(rec);
    clocked.add(`${rec.unit}/${rec.attempt}`);
    await save();
  }

  /** `text` for a follow-up. The host may only be able to start a new session, which needs the brief. */
  async function prepare(rec: Worker, subject: string, text: string): Promise<void> {
    const request = randomUUID();
    const file = join(folder, 'told', `${rec.unit}-${rec.attempt}-${request}.md`);
    await mkdir(dirname(file), { recursive: true });
    await writeWhole(file, `${text}\n\nIf you no longer have your task, it is in ${rec.brief}: skip its \`apex base\` step, this worktree holds your work.\n`);
    rec.send = { subject, file, request };
    rec.outcome = undefined;
    await save();
  }

  /** The agent that a follow-up made and whose answer was lost: a newer one than the worker's in its worktree. */
  async function made(rec: Worker): Promise<string | undefined> {
    const newest = await find(rec);
    return newest === rec.dispatch ? undefined : newest;
  }

  /**
   * Sends the follow-up that is saved. After a cut the host is asked for its agent first, since it may not know the number
   * any more; else it is sent again with that number.
   */
  async function send(rec: Worker, cut = false): Promise<Chat | undefined> {
    let sent: { agent: string; chat: Chat };
    try {
      const agent = cut ? await made(rec) : undefined;
      // one that lacks the line judged last is not the chat that wrote it
      sent = agent
        ? { agent, chat: rec.said && !(await host.read(agent)).replies.some((reply) => reply.id === rec.said) ? 'new' : 'reopened' }
        : await host.followUp(session(), rec.dispatch!, rec.send!);
    } catch (error) {
      if (!(error instanceof HostError && error.kind === 'refused')) throw error;
      await failed(rec, `could not be sent on: ${error.message}`);
      return undefined;
    }
    rec.earlier.push(rec.dispatch!);
    Object.assign(rec, { dispatch: sent.agent, chat: sent.chat, send: undefined,released: false, state: null, line: null, report: null, ask_since: null, stalled: false });
    clocks(rec);
    await save();
    return sent.chat;
  }

  /** the messages that tell it to decide alone */
  const toldAlone = (read: Transcript) => read.heard.filter(({ text }) => text.includes(ALONE)).map(({ id }) => id);

  /** A result that came after the host told it to decide alone. Only one that asked there can have been told. */
  function choseAlone(rec: Worker, read: Transcript, mine: Question[] | undefined): boolean {
    if (mine && !mine.some((q) => q.asks)) return false;
    return (
      toldAlone(read).some((id) => !rec.dealt.heard.includes(id)) ||
      !!mine?.some((q) => q.asks && !q.answered && !rec.dealt.questions.includes(q.id))
    );
  }

  /** The reply line that it wrote since it was last judged, or none. */
  const answerOf = (rec: Worker, read: Transcript) => {
    const last = read.replies.at(-1);
    return last && last.id !== rec.said ? last.line : '';
  };

  /** The worker's turn is over, with `line` or with none. */
  async function judge(rec: Worker, read: Transcript, line: string, mine: Question[] | undefined): Promise<Outcome> {
    rec.said = read.replies.at(-1)?.id ?? rec.said;
    const asks = line.startsWith('question ');
    if (!asks && choseAlone(rec, read, mine)) {
      rec.chose = true;
      if (rec.sentBack) return failed(rec, 'twice gave a result after it was told that nobody coordinates');
      const stuck = await release(rec);
      // the outcome is kept, so that nobody starts beside it
      if (stuck) return failed(rec, stuck.why);
      rec.line = line || null;
      rec.sentBack = true;
      await prepare(rec, 'Take back what you chose', TAKE_IT_BACK);
      return (await send(rec)) ? { kind: 'working', sent: 'back' } : rec.outcome!;
    }
    if (!line) return failed(rec, `ended its turn with no reply line (${rec.state})`);
    if (!asks) return finish(rec, { kind: 'done', line }, line);
    const question = (await report(rec))?.data.question;
    if (!question) return failed(rec, 'ended with a question, and its report holds none that can be read');
    rec.sentBack = false;
    rec.dealt = {
      heard: toldAlone(read),
      questions: (mine ?? []).filter((q) => q.asks && !q.answered).map((q) => q.id),
    };
    rec.ask_since = seconds();
    const text = typeof question === 'string' ? question : JSON.stringify(question);
    return finish(rec, { kind: 'asking', who: { unit: rec.unit, role: rec.role }, question: text, since: new Date(now()).toISOString() }, line);
  }

  /** A question asked inside the host gets its reply at once, so that no agent waits there. */
  async function replyTo(rec: Worker, question: Question): Promise<void> {
    const file = join(folder, 'told', 'end-with-it.md');
    await mkdir(dirname(file), { recursive: true });
    await writeWhole(file, `${END_WITH_IT}\n`);
    rec.replies[question.id] ??= randomUUID();
    await save();
    try {
      await host.answer(session(), question.id, file, rec.replies[question.id]!);
    } catch (error) {
      // it stays open, and the worker does not count as idle
      if (!(error instanceof HostError && error.kind === 'refused')) throw error;
    }
  }

  async function running(rec: Worker, got: Look, mine: Question[] | undefined): Promise<Outcome> {
    const at = seconds();
    const open = (mine ?? []).filter((q) => q.asks && !q.answered);
    for (const question of open) await replyTo(rec, question);
    for (const { prompt } of mine ?? []) {
      if (!prompt || permissions === 'owner' || rec.denied.includes(prompt)) continue;
      try {
        await host.deny(session(), rec.dispatch!, prompt, 'No permission is given in this run. Find another way, or end your turn with a question.');
      } catch (error) {
        if (!(error instanceof HostError && error.kind === 'refused')) throw error;
        return failed(rec, `waits for a permission that can only be allowed: ${error.message}`);
      }
      rec.denied.push(prompt);
    }

    const limit = mine?.find((q) => !q.prompt && q.until && Date.parse(q.until) > at * 1000);
    if (limit) {
      if (rec.stopAtLimit) return failed(rec, `stopped at its usage limit, which lasts until ${limit.until}`);
      rec.started += at - rec.seen;
    }
    rec.seen = at;
    const most = LIMIT_S[rec.role] ?? LIMIT_S.executor!;
    if (!limit && at - rec.started > most && !rec.looked) return failed(rec, `ran past its limit of ${most} s`);

    if (got.idle && !got.waiting && !open.length && !limit) {
      rec.idle_since ??= at;
      if (at - rec.idle_since >= IDLE_S) {
        const read = await host.read(rec.dispatch!);
        const line = answerOf(rec, read);
        if (rec.looked || line) return judge(rec, read, line, mine);
        rec.looked = true;
        rec.idle_since = at;
      }
    } else {
      rec.idle_since = null;
      rec.looked = false;
    }

    const ago = /^(\d+)(mo|m|h|d|y) ago$/.exec(got.lastActivity ?? '');
    const quiet = ago && !got.idle ? Number(ago[1]) * AGO[ago[2]!]! : 0;
    const told = quiet >= STALL_MIN && !rec.stalled;
    if (told) rec.stalled = true;
    await save();
    return { kind: 'working', ...(told ? { quiet } : {}), ...(limit ? { waits: { why: limit.text, until: limit.until! } } : {}) };
  }

  async function look(key: string): Promise<Outcome> {
    const rec = get(key);
    if (rec.outcome) return (await release(rec)) ?? rec.outcome;
    if (rec.send) return (await send(rec, true)) ? { kind: 'working' } : rec.outcome!;
    if (!rec.dispatch) {
      await begin(rec, true);
      return rec.outcome ?? { kind: 'working' };
    }
    if (!clocked.has(key)) {
      clocked.add(key);
      clocks(rec);
    }
    const got = await host.look(rec.dispatch);
    rec.state = got.end ?? 'ready';
    const ids = [rec.dispatch, ...rec.earlier];
    const mine = (await host.questions(session()))?.filter((q) => ids.includes(q.agent));
    if (!got.end && !got.exited) return running(rec, got, mine);
    let read = await host.read(rec.dispatch);
    let whole = true;
    if (read.replies.length) {
      const before = read.text;
      await sleep(WHOLE_MS);
      read = await host.read(rec.dispatch);
      whole = read.text === before;
    }
    const line = answerOf(rec, read);
    if (!line || !whole) {
      rec.settled_since ??= seconds();
      if (seconds() - rec.settled_since < LINE_S) {
        await save();
        return { kind: 'working' };
      }
    }
    return judge(rec, read, line, mine);
  }

  return {
    look,

    /** Starts the worker, or takes it up again. Returns its key in `records`. */
    async start(want: Want): Promise<string> {
      const key = `${want.unit}/${want.attempt}`;
      let rec = records[key] as Worker | undefined;
      const cut = !!rec;
      if (!rec) {
        for (const other of all()) {
          if (!other.outcome || other.released || !other.dispatch) continue;
          const stuck = await release(other);
          if (stuck) throw new Error(`nobody starts beside ${other.unit}: ${stuck.why}`);
        }
        const { unit, role, attempt, worktree, agent, model, title, brief, stopAtLimit = false } = want;
        rec = {
          ...newWorker({ unit, role, worktree, attempt }),
          agent, model, title, brief, stopAtLimit, request: randomUUID(), earlier: [], replies: {}, denied: [],
          sentBack: false, dealt: { heard: [], questions: [] }, seen: seconds(), looked: false, stalled: false,
        };
        records[key] = rec;
        await save();
      }
      if (!rec.dispatch && !rec.outcome) await begin(rec, cut);
      return key;
    },

    /** The owner's word, or whoever decides, on what `look` said it asks. */
    async answer(key: string, text: string): Promise<Chat | undefined> {
      const rec = get(key);
      if (rec.outcome?.kind !== 'asking') throw new Error(`the worker ${key} has asked nothing`);
      const stuck = await release(rec);
      if (stuck) throw new Error(stuck.why);
      await prepare(rec, 'The answer to your question', `You asked:\n${rec.outcome.question}\n\nThe answer:\n${text}\n\nCarry on, and end as before.`);
      return send(rec);
    },

    /** Ends the agent at once. Its worktree and what it wrote stay. */
    async stop(key: string): Promise<Outcome> {
      const rec = get(key);
      // a follow-up or a start that was not answered may have made an agent: it is looked for, and nothing is sent
      const agent = rec.send && (await made(rec));
      if (agent) {
        rec.earlier.push(rec.dispatch!);
        Object.assign(rec, { dispatch: agent, released: false });
      }
      if (!rec.dispatch && !rec.outcome) rec.dispatch = (await find(rec)) ?? null;
      return finish(rec, { kind: 'stopped' }, rec.line ?? 'failed: stopped', true);
    },
  };
}
