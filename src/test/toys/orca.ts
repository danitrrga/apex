// referent: apex tests/fake_orca.py: what a toy Orca refuses, rewritten. The shape of each answer is the one Orca 1.4.321 gave
//  in one trial; names, paths and ids are toy ones.
//
// An Orca in memory with a clock that the test moves. It refuses what the real one refuses, and the flags its help does not have.
import type { Output } from '../../system/programs.ts';

const SESSION_VARS = ['ORCA_AGENT_SESSION_ID', 'ORCA_AGENT_SESSION_SPAWN_TOKEN', 'ORCA_STRUCTURED_SESSION', 'ORCA_TERMINAL_HANDLE'];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** The flags of each command, from its `--help`. `--json` goes with all of them. */
const FLAGS: Record<string, string> = {
  status: '',
  'repo list': '',
  'repo add': '--path',
  'repo hide': '--repo',
  'worktree create': '--repo --name --base-branch --branch --setup --comment --parent-worktree --no-parent --retry-request',
  'worktree rm': '--worktree --delete-branch',
  'worktree list': '--limit',
  'terminal create': '--worktree --title',
  'terminal show': '--terminal',
  'terminal close': '--terminal',
  'terminal list': '--worktree --limit',
  'orchestration run-create': '--objective --from --retry-request',
  'orchestration run-use': '--id --from --retry-request',
  'orchestration worker-start': '--spec-file --run --agent --model --worktree --from --task-title --retry-request',
  'orchestration worker-show': '--dispatch',
  'orchestration worker-read': '--dispatch --source --cursor --limit',
  'orchestration worker-list': '--run --full --limit --cursor',
  'orchestration worker-stop': '--dispatch --retry-request',
  'orchestration worker-release': '--dispatch --retry-request',
  'orchestration send': '--to --subject --body-file --type --from --retry-request',
  'orchestration reply': '--id --body-file --from --retry-request',
  'orchestration inbox': '--run --full --limit',
  'orchestration check': '--terminal --run --peek --all --types --full',
  'orchestration deny': '--dispatch --prompt --reason --from --retry-request',
};

/**
 * What goes wrong with the next call of a command. `lost`: done, and the answer never comes (the CLI's time limit). `dead`:
 * done, and the CLI dies with text that is no JSON. `missing` and `restarting`: not done.
 */
export type Fault = 'lost' | 'dead' | 'missing' | 'restarting' | { code: string; message: string } | { result: object };

export interface ToyWorker {
  dispatch: string;
  run: string;
  workspace: string;
  agent: string;
  model: string;
  brief: string;
  state: 'ready' | 'succeeded' | 'failed' | 'stopped';
  released: boolean;
  liveness: 'live' | 'exited';
  activity: 'working' | 'idle';
  transcript: { role: 'user' | 'assistant'; blocks: object[] }[];
}

interface Message {
  id: string;
  run_id: string;
  from_handle: string;
  to_handle: string;
  subject: string;
  body: string;
  type: string;
  thread_id: string | null;
  payload: string | null;
  read: number;
  created_at: string;
}

class Refusal {
  code: string;
  message: string;
  constructor(code: string, message = code) {
    this.code = code;
    this.message = message;
  }
}

export class ToyOrca {
  time = 0;
  calls: { args: string[]; env: NodeJS.ProcessEnv; timeoutMs: number; at: number }[] = [];
  repos: string[] = [];
  /** projects that are hidden from the sidebar */
  hidden = new Set<string>();
  worktrees = new Map<string, { id: string; path: string; branch: string; head: string }>();
  terminals = new Map<string, { title: string; worktree: string; open: boolean; orphaned?: boolean }>();
  /** run id to the terminal that coordinates it */
  runs = new Map<string, string | undefined>();
  workers: ToyWorker[] = [];
  messages: Message[] = [];
  faults = new Map<string, Fault[]>();
  /** worktrees that Orca has not discovered yet: the calls that must still fail */
  undiscovered = 0;
  pageSize = 100;
  /** messages of one `worker-read` page; the real one gives 50 at most, whatever `--limit` asks */
  readPage = 50;
  /** a message keeps its id in a chat that goes on, which holds the same messages */
  private ids = new WeakMap<object, string>();
  sourceChanges = 0;
  stopUnknown = false;
  private serial = 0;
  replays = new Map<string, unknown>();

  now = (): number => this.time;
  sleep = async (ms: number): Promise<void> => {
    this.time += ms;
  };

  fail(command: string, ...faults: Fault[]): void {
    this.faults.set(command, [...(this.faults.get(command) ?? []), ...faults]);
  }

  count(command: string): number {
    return this.calls.filter((call) => commandOf(call.args) === command).length;
  }

  private id(prefix: string): string {
    return `${prefix}_${++this.serial}`;
  }

  private post(message: Partial<Message> & { run_id: string; type: string; from_handle: string }): Message {
    const id = this.id('msg');
    const full: Message = { id, to_handle: `run:${message.run_id}`, subject: '', body: '', thread_id: null, payload: null, read: 0, created_at: '1970-01-01T00:00:00Z', ...message };
    this.messages.push(full);
    return full;
  }

  worker(dispatch: string): ToyWorker {
    const found = this.workers.find((worker) => worker.dispatch === dispatch);
    if (!found) throw new Refusal('dispatch_not_found', `Worker Dispatch ${dispatch} was not found.`);
    return found;
  }

  says(dispatch: string, ...texts: string[]): void {
    for (const text of texts) this.worker(dispatch).transcript.push({ role: 'assistant', blocks: [{ type: 'text', text }] });
  }

  settles(dispatch: string, state: 'succeeded' | 'failed' = 'succeeded'): void {
    Object.assign(this.worker(dispatch), { state, liveness: 'exited', activity: 'idle' });
  }

  /** A worker's `ask`: as the real one, a question is threaded on itself. */
  asks(dispatch: string, question: string, type = 'question', payload: object = {}): string {
    const { run } = this.worker(dispatch);
    const message = this.post({ run_id: run, type, from_handle: `dispatch:${dispatch}`, body: question, payload: JSON.stringify({ dispatchId: dispatch, ...payload }) });
    if (type === 'question') message.thread_id = message.id;
    return message.id;
  }

  answered(question: string): boolean {
    return this.messages.some((message) => message.thread_id === question && message.id !== question);
  }

  /** Trial 7: whoever waits for an answer in a run whose terminal is closed is told to decide alone. */
  closeTerminal(handle: string): void {
    const terminal = this.terminals.get(handle);
    if (terminal) terminal.open = false;
    for (const [run, bound] of this.runs) {
      if (bound !== handle) continue;
      for (const message of this.messages) {
        if (message.run_id !== run || message.type !== 'question' || this.answered(message.id)) continue;
        const text = `No one coordinates Run ${run} now, so no one will read your question. Decide it yourself and say what you chose when you report.`;
        this.worker(message.from_handle.replace('dispatch:', '')).transcript.push({ role: 'user', blocks: [{ type: 'text', text }] });
      }
    }
  }

  run = async (args: string[], options: { env: NodeJS.ProcessEnv; timeoutMs: number }): Promise<Output> => {
    this.calls.push({ args, ...options, at: this.time });
    const command = commandOf(args);
    const fault = this.faults.get(command)?.shift();
    if (fault === 'missing') throw new Error('program not found on PATH: orca');
    try {
      const carried = SESSION_VARS.find((name) => options.env[name] !== undefined);
      if (carried) throw new Refusal('consumer_fenced', `the call carried ${carried}`);
      if (fault === 'restarting') throw new Refusal('runtime_unavailable', 'Orca is restarting');
      if (typeof fault === 'object' && 'code' in fault) throw new Refusal(fault.code, fault.message);
      if (typeof fault === 'object') return { code: 1, stdout: JSON.stringify({ ok: false, result: fault.result }), stderr: '' };
      const result = this.answer(command, args);
      if (fault === 'lost') throw new Error(`orca did not end within ${options.timeoutMs} ms`);
      if (fault === 'dead') return { code: 1, stdout: 'Segmentation fault', stderr: '' };
      return { code: 0, stdout: JSON.stringify({ ok: true, result }), stderr: '' };
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      const { code, message } = error;
      return { code: 1, stdout: JSON.stringify({ ok: false, error: { code, message } }), stderr: `error: ${code}: ${message}` };
    }
  };

  private answer(command: string, args: string[]): unknown {
    const known = FLAGS[command];
    const flags = args.filter((word) => word.startsWith('--'));
    const unknown = flags.find((flag) => flag !== '--json' && !known?.split(' ').includes(flag));
    if (known === undefined || unknown) throw new Refusal('invalid_argument', `Unknown command or flag: ${command} ${unknown ?? ''}`);
    const flag = (name: string) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined);
    const request = flag('--retry-request');
    if (request !== undefined) {
      if (!UUID.test(request)) throw new Refusal('invalid_argument', '--retry-request must be the UUID Orca reported for the original request');
      if (this.replays.has(request)) return this.replays.get(request);
      // seen on the real one: a workspace takes a number only for a request it knows, every other change takes a new one too
      if (command === 'worktree create') throw new Refusal('retry_not_replayable', `Worktree create request ${request} is no longer in this host's active or recent create ledger. Nothing was created by this retry`);
    }
    const result = this.does(command, args, flag);
    // a refusal leaves no record (`request-show` says `absent`), so only a result is replayed
    if (request !== undefined) this.replays.set(request, result);
    return result;
  }

  /** Only the terminal a run is bound to coordinates it. */
  private sender(flag: (name: string) => string | undefined, run?: string): string {
    const from = flag('--from');
    if (from === undefined) throw new Refusal('no_active_sender_terminal', 'Could not determine the calling terminal. Pass --from.');
    if (!this.terminals.get(from)?.open) throw new Refusal('stable_pane_required', 'The coordinator terminal has no stable pane identity.');
    if (run !== undefined && this.runs.get(run) !== from) throw new Refusal('consumer_fenced', `This caller is not bound to Run ${run}.`);
    return from;
  }

  private does(command: string, args: string[], flag: (name: string) => string | undefined): unknown {
    const selector = (flag('--worktree') ?? '').replace(/^(path|id):/, '');
    switch (command) {
      case 'status':
        return { app: { running: true }, runtime: { state: 'ready', reachable: true, appVersion: '1.4.321' } };
      case 'repo list':
        return { repos: this.repos.map((path, i) => ({ id: `repo${i}`, path })) };
      case 'repo add':
        this.repos.push(flag('--path')!);
        return { repo: { path: flag('--path') } };
      case 'repo hide': {
        const path = this.repos[Number(flag('--repo')!.replace('id:repo', ''))];
        if (path === undefined) throw new Refusal('repo_not_found');
        this.hidden.add(path);
        return { repo: { path } };
      }
      case 'worktree create': {
        // Orca gives a taken name `-2`, in the name and in the folder
        const asked = flag('--name')!;
        const name = [...this.worktrees.values()].some((tree) => tree.path === `/toy/workspaces/${asked}`) ? `${asked}-2` : asked;
        const repo = flag('--repo')!.replace('path:', '');
        // seen on the real one: a worktree is no repository it knows, and each new workspace has a terminal from the start
        if (!this.repos.includes(repo) || [...this.worktrees.values()].some((tree) => tree.path === repo)) throw new Refusal('repo_not_found');
        this.terminals.set(this.id('term'), { title: name, worktree: `/toy/workspaces/${name}`, open: true });
        const row = { id: `repo0::/toy/workspaces/${name}`, path: `/toy/workspaces/${name}`, branch: `refs/heads/${flag('--branch') ?? name}`, head: 'a'.repeat(40), displayName: name };
        this.worktrees.set(row.id, row);
        return { worktree: row };
      }
      case 'worktree list':
        return { worktrees: [...this.worktrees.values()], truncated: false };
      case 'worktree rm': {
        const row = this.worktrees.get(selector);
        if (!row) throw new Refusal('selector_not_found');
        this.worktrees.delete(selector);
        return { removed: true, branchDeleted: false, branchDeleteOutcome: 'preserved' };
      }
      case 'terminal create': {
        if (this.undiscovered > 0) {
          this.undiscovered--;
          throw new Refusal('selector_not_found');
        }
        if (!this.repos.includes(selector)) throw new Refusal('selector_not_found');
        const handle = this.id('term');
        this.terminals.set(handle, { title: flag('--title')!, worktree: selector, open: true });
        return { terminal: { handle, title: flag('--title'), worktreePath: selector } };
      }
      case 'terminal show': {
        const handle = flag('--terminal')!;
        const terminal = this.terminals.get(handle);
        if (!terminal) throw new Refusal('terminal_handle_stale');
        const { title, worktree, open, orphaned = false } = terminal;
        const gone = open ? {} : { exitCause: { kind: 'operator_close' } };
        return { terminal: { handle, title, worktreePath: worktree, connected: open, orphaned: orphaned || !open, ...gone } };
      }
      case 'terminal close': {
        const handle = flag('--terminal')!;
        if (!this.terminals.has(handle)) throw new Refusal('terminal_handle_stale');
        this.closeTerminal(handle);
        return { close: { handle, ptyKilled: true } };
      }
      case 'terminal list': {
        const rows = [...this.terminals].filter(([, t]) => t.open && t.worktree === selector).map(([handle, t]) => ({ handle, title: t.title }));
        return { terminals: rows.slice(0, this.pageSize), totalCount: rows.length, truncated: rows.length > this.pageSize };
      }
      case 'orchestration run-create': {
        const from = this.sender(flag);
        const run = this.id('run');
        this.runs.set(run, from);
        return { runId: run, objective: flag('--objective') };
      }
      case 'orchestration run-use': {
        const from = this.sender(flag);
        const run = flag('--id')!;
        if (!this.runs.has(run)) throw new Refusal('run_not_found', `Run ${run} was not found or is inspect-only.`);
        // binds the run to the caller and lets go of every other run of the caller
        for (const [other, bound] of this.runs) if (bound === from) this.runs.set(other, undefined);
        this.runs.set(run, from);
        return { runId: run };
      }
      case 'orchestration worker-start': {
        const run = flag('--run')!;
        this.sender(flag, run);
        if (!flag('--worktree')?.startsWith('path:')) throw new Refusal('invalid_argument', 'worker-start takes --worktree path: here');
        if (this.undiscovered > 0) {
          this.undiscovered--;
          throw new Refusal('selector_not_found', 'No workspace matches. Nothing was started; no effects were applied.');
        }
        const dispatch = this.id('ctx');
        this.workers.push({ dispatch, run, workspace: selector, agent: flag('--agent')!, model: flag('--model')!, brief: flag('--spec-file')!, state: 'ready', released: false, liveness: 'live', activity: 'working', transcript: [] });
        return { dispatchId: dispatch, taskId: this.id('task'), runId: run, state: 'ready' };
      }
      case 'orchestration worker-show': {
        const w = this.worker(flag('--dispatch')!);
        return { dispatchId: w.dispatch, runId: w.run, state: w.state, stage: 'input_accepted', liveness: w.liveness, activity: w.activity, lastActivity: 'just now', workspace: `repo0::${w.workspace}`, waitingOnHuman: 'unknown' };
      }
      case 'orchestration worker-read': {
        const w = this.worker(flag('--dispatch')!);
        const cursor = flag('--cursor');
        if (cursor !== undefined && this.sourceChanges > 0) {
          this.sourceChanges--;
          throw new Refusal('source_changed', 'The worker output source changed. Start a fresh worker-read without the old cursor.');
        }
        // with no cursor it is the last 50 messages, and a cursor only goes forward from there
        const from = Number(cursor ?? Math.max(0, w.transcript.length - 50));
        const page = w.transcript.slice(from, from + this.readPage);
        const next = String(from + page.length);
        const messages = page.map((message) => {
          if (!this.ids.has(message)) this.ids.set(message, this.id('orca:msg'));
          return { id: this.ids.get(message)!, ...message };
        });
        return { dispatchId: w.dispatch, source: 'transcript', transcript: { messages, nextCursor: next, limited: from + messages.length < w.transcript.length }, cursor: next };
      }
      case 'orchestration worker-list': {
        const rows = this.workers.filter((w) => w.run === flag('--run')).reverse();
        const full = args.includes('--full');
        const page = rows.slice(0, this.pageSize);
        const more = rows.length > page.length;
        return {
          workers: page.map((w) => ({
            dispatchId: w.dispatch,
            workerState: w.state,
            agentTerminalHandle: `structworker_${w.dispatch}`,
            // a released row keeps its path in `projection` only
            resource: full && !w.released ? { worktreeId: `repo0::${w.workspace}` } : null,
            ...(full ? { projection: { workspace: { id: `repo0::${w.workspace}` } } } : {}),
          })),
          page: { limit: this.pageSize, total: rows.length, hasMore: more, nextCursor: more ? 'eyJ2IjoyfQ' : null },
        };
      }
      case 'orchestration worker-stop': {
        const w = this.worker(flag('--dispatch')!);
        if (this.stopUnknown) throw new Refusal('stop_unknown', `Stop of ${w.dispatch} is unconfirmed.`);
        if (w.state === 'ready') Object.assign(w, { state: 'stopped', liveness: 'exited' });
        return { dispatchId: w.dispatch, processAction: 'closed_agent_terminal' };
      }
      case 'orchestration worker-release': {
        const w = this.worker(flag('--dispatch')!);
        if (w.state === 'ready') throw new Refusal('dispatch_inactive', 'only a settled worker can release');
        w.released = true;
        return { dispatchId: w.dispatch, released: 'released' };
      }
      case 'orchestration send': {
        const to = flag('--to')!;
        const w = this.worker(to.replace('dispatch:', ''));
        const from = this.sender(flag, w.run);
        if (flag('--type') === 'escalation') throw new Refusal('sender_not_assignee', 'No active Dispatch belongs to this message sender.');
        const message = this.post({ run_id: w.run, type: flag('--type') ?? 'status', from_handle: `run:${w.run}`, to_handle: to, subject: flag('--subject')!, body: flag('--body-file')! });
        if (w.state === 'ready') return { messageId: message.id, from };
        const dispatch = this.id('ctx');
        const delivery = w.released ? 'reopened' : 'follow_up';
        this.workers.push({ ...w, dispatch, state: 'ready', released: false, liveness: 'live', activity: 'working', transcript: [...w.transcript] });
        return { messageId: message.id, delivery, followUpOf: w.dispatch, dispatchId: dispatch };
      }
      case 'orchestration reply': {
        const question = this.messages.find((message) => message.id === flag('--id'));
        if (!question) throw new Refusal('message_not_found', `no message ${flag('--id')}`);
        this.sender(flag, question.run_id);
        const reply = this.post({ run_id: question.run_id, type: 'status', from_handle: `run:${question.run_id}`, to_handle: question.from_handle, subject: `Re: ${question.subject}`, body: flag('--body-file')!, thread_id: question.id });
        return { messageId: reply.id };
      }
      case 'orchestration inbox': {
        const rows = this.messages.filter((message) => message.run_id === flag('--run')).slice(-Number(flag('--limit')));
        return { messages: rows, count: rows.length };
      }
      case 'orchestration check': {
        if (args.includes('--peek') && args.includes('--all')) throw new Refusal('invalid_argument', 'Choose at most one message read mode: --unread, --peek, or --all.');
        const rows = this.messages.filter((message) => message.run_id === flag('--run') && !message.read);
        // a consuming check tells a waiting worker to decide alone
        if (!args.includes('--peek')) for (const message of rows) message.read = 1;
        return { messages: rows };
      }
      case 'orchestration deny':
        this.sender(flag, this.worker(flag('--dispatch')!).run);
        return { dispatchId: flag('--dispatch'), denied: true };
      default:
        throw new Refusal('invalid_argument', `the toy does not know ${command}`);
    }
  }
}

export function commandOf(args: string[]): string {
  return args.slice(0, args[0] === 'orchestration' || args[0] === 'repo' || args[0] === 'worktree' || args[0] === 'terminal' ? 2 : 1).join(' ');
}
