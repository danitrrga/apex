// referent: apex lib/apex/execute/orca.py: the rules about calls to Orca, rewritten. Differs: every change to Orca carries a
// number, so a lost answer is asked again with the same one; the sender is in the home folder.
import { randomUUID } from 'node:crypto';
import { homedir } from 'node:os';
import { samePath } from '../system/files.ts';
import { run as runProgram, type Output } from '../system/programs.ts';
import { HostError, type Agent, type End, type Host, type Question, type Reply, type Session, type Transcript } from './host.ts';

const SESSION_VARS = ['ORCA_AGENT_SESSION_ID', 'ORCA_AGENT_SESSION_SPAWN_TOKEN', 'ORCA_STRUCTURED_SESSION', 'ORCA_TERMINAL_HANDLE'];
const CALL_MS = 120_000;
const RETRY_MS = 300_000;
const RETRY_PAUSE_MS = 2_000;
const RETRY_PAUSE_MAX_MS = 30_000;
const DISCOVER_MS = 60_000;
const DISCOVER_PAUSE_MS = 1_000;
const PAGE = 500;
const SETTLED: readonly string[] = ['succeeded', 'failed', 'stopped'];
/** Orca was not reached, so nothing was done. */
const NOT_REACHED = /runtime_unavailable|connection refused|econnrefused/i;
/** Orca may have been reached. */
const CUT = /connection reset|econnreset|timed out|runtime_timeout/i;
const GONE = /terminal_not_found|terminal_handle_stale/;
const SENDER_LOST = /consumer_fenced|terminal_not_found|terminal_handle_stale|stable_pane_required/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const REPLY = /^(done|wrong-base|question|failed|reviewed|verdicts) ((?:(?:[A-Za-z]:[\\/]|\/).*|\S+)report\.json)((?: \w+=\d+)*)$/;

export interface OrcaOptions {
  run?: (args: string[], options: { env: NodeJS.ProcessEnv; timeoutMs: number }) => Promise<Output>;
  now?: () => number;
  sleep?: (ms: number) => Promise<unknown>;
  env?: NodeJS.ProcessEnv;
  home?: string;
}

type Json = Record<string, any>;

interface How {
  /** asking twice does no harm: a read, or a change that carries its number */
  again: boolean;
  once?: boolean;
  /** a worktree Orca has not discovered yet is waited for */
  discover?: boolean;
}

const READ: How = { again: true };

/** One answer of the CLI: the result, or why there is none. */
type Answer = { result: Json } | { error: HostError; retry: 'safe' | 'if-harmless' | 'no' };

function parsed(out: Output, command: string): Answer {
  let body: Json | undefined;
  try {
    body = JSON.parse(out.stdout) as Json;
  } catch {
    // no JSON: said below
  }
  if (out.code === 0 && body?.ok === true) return { result: body.result ?? {} };
  const error = body?.error;
  const result = body?.result;
  const why =
    typeof error?.code === 'string'
      ? `${error.code}: ${error.message}`
      : result
        ? `${result.state}: ${result.lastError}`
        : (out.stderr.trim() || out.stdout.trim()).slice(0, 200);
  const made = (kind: HostError['kind']) => new HostError(kind, `orca ${command} failed (exit ${out.code}): ${why}`);
  // a CLI that died with nothing readable says nothing about what it did
  if (body?.ok !== false) return { error: made('unsure'), retry: 'if-harmless' };
  if (/outcome_unknown|stop_unknown/.test(out.stdout) || result?.residualResources?.length) return { error: made('unsure'), retry: 'no' };
  if (NOT_REACHED.test(why)) return { error: made('down'), retry: 'safe' };
  if (CUT.test(why)) return { error: made('unsure'), retry: 'if-harmless' };
  return { error: made('refused'), retry: 'no' };
}

/** The first string under one of `keys`, wherever Orca nests it. */
function find(node: unknown, key: string): string | undefined {
  if (!node || typeof node !== 'object') return undefined;
  const own = (node as Json)[key];
  if (typeof own === 'string' && own) return own;
  for (const value of Object.values(node)) {
    const found = find(value, key);
    if (found) return found;
  }
  return undefined;
}

function uuid(request: string): string {
  if (!UUID.test(request)) throw new Error(`the number of a request must be a UUID, not "${request}"`);
  return request;
}

const ended = (state: unknown): End | undefined => (SETTLED.includes(state as string) ? (state as End) : undefined);

/** Waits on a person unless Orca proves it does not: `unknown` and an absent field are no proof. */
function waits(got: Json): boolean {
  if ('waitingOnHuman' in got) return got.waitingOnHuman !== false && got.waitingOnHuman !== 'no';
  return got.observation && 'agentWait' in got.observation ? !!got.observation.agentWait : true;
}

function replyOf(line: string): Omit<Reply, 'id'> | undefined {
  const whole = line.trim();
  const match = REPLY.exec(whole);
  if (!match) return undefined;
  const commits = / commits=(\d+)/.exec(match[3]!)?.[1];
  return { word: match[1]!, path: match[2]!, line: whole, ...(commits === undefined ? {} : { commits: Number(commits) }) };
}

export function orcaHost(options: OrcaOptions = {}): Host {
  const {
    run = (args, opts) => runProgram('orca', args, opts),
    now = Date.now,
    sleep = (ms: number) => new Promise((done) => setTimeout(done, ms)),
    home = homedir(),
  } = options;
  const env = Object.fromEntries(Object.entries(options.env ?? process.env).filter(([name]) => !SESSION_VARS.includes(name.toUpperCase())));

  async function attempt(args: string[]): Promise<Answer> {
    const command = args.slice(0, 2).join(' ');
    try {
      return parsed(await run([...args, '--json'], { env, timeoutMs: CALL_MS }), command);
    } catch (thrown) {
      const { message, syscall } = thrown as NodeJS.ErrnoException;
      // no program: Orca updating itself leaves none for a minute or more, and nothing was run
      const none = message.startsWith('program not found') || !!syscall?.startsWith('spawn');
      const error = new HostError(none ? 'down' : 'unsure', `orca ${command}: ${message}`);
      return { error, retry: none ? 'safe' : 'if-harmless' };
    }
  }

  async function call(args: string[], how: How): Promise<Json> {
    const started = now();
    let pause = RETRY_PAUSE_MS;
    for (;;) {
      const answer = await attempt(args);
      if ('result' in answer) return answer.result;
      const { error, retry } = answer;
      if (how.discover && error.message.includes('selector_not_found') && now() - started < DISCOVER_MS) {
        await sleep(DISCOVER_PAUSE_MS);
        continue;
      }
      if (retry === 'no' || (retry === 'if-harmless' && !how.again)) throw error;
      if (how.once || now() - started >= RETRY_MS) throw new HostError('down', error.message);
      await sleep(pause);
      pause = Math.min(pause * 2, RETRY_PAUSE_MAX_MS);
    }
  }

  /** A change that carries its number, so it may be asked until it is answered. */
  const change = (args: string[], request: string = randomUUID(), how: Partial<How> = {}) =>
    call([...args, '--retry-request', request], { again: true, ...how });

  /** As `change`, from the thread's sender. */
  async function send(session: Session, args: string[], request?: string, how?: Partial<How>): Promise<Json> {
    try {
      return await change([...args, '--from', session.terminal], request, how);
    } catch (error) {
      if (error instanceof HostError && error.kind === 'refused' && SENDER_LOST.test(error.message)) throw new HostError('sender', error.message);
      throw error;
    }
  }

  async function ensureRepo(path: string): Promise<void> {
    const { repos = [] } = await call(['repo', 'list'], READ);
    if ((repos as Json[]).some((repo) => samePath(String(repo.path), path))) return;
    await call(['repo', 'add', '--path', path], { again: false });
  }

  async function terminals(path: string): Promise<{ id: string; title: string }[]> {
    const got = await call(['terminal', 'list', '--worktree', `path:${path}`], READ);
    if (!Array.isArray(got.terminals) || got.truncated) throw new HostError('unsure', `orca terminal list did not tell all terminals of ${path}`);
    return got.terminals.map((row: Json) => ({ id: row.handle, title: row.title }));
  }

  /** Orca opens a terminal in each new workspace, and no run leaves a tab behind. */
  async function closeTerminals(path: string): Promise<void> {
    for (const { id } of await terminals(path)) await call(['terminal', 'close', '--terminal', id], READ);
  }

  async function terminalGone(handle: string): Promise<boolean> {
    try {
      const { terminal } = await call(['terminal', 'show', '--terminal', handle], READ);
      // `orphaned` alone is a terminal made in the background that no pane has taken yet
      return !!terminal?.exitCause || terminal?.connected === false;
    } catch (error) {
      if (error instanceof HostError && error.kind === 'refused' && GONE.test(error.message)) return true;
      throw error;
    }
  }

  async function newTerminal(): Promise<string> {
    await ensureRepo(home);
    const title = `apex sender ${randomUUID()}`;
    try {
      const got = await call(['terminal', 'create', '--worktree', `path:${home}`, '--title', title], { again: false, discover: true });
      const handle = find(got, 'handle');
      if (handle) return handle;
      throw new HostError('unsure', 'orca terminal create named no handle');
    } catch (error) {
      if (!(error instanceof HostError) || error.kind !== 'unsure') throw error;
      // `terminal create` takes no number: the one it may have made is known by its title
      const made = (await terminals(home)).find((terminal) => terminal.title === title);
      if (!made) throw error;
      return made.id;
    }
  }

  async function agents(session: Session): Promise<Agent[]> {
    const got = await call(['orchestration', 'worker-list', '--run', session.orca_run, '--full'], READ);
    if (!Array.isArray(got.workers) || got.page?.hasMore || got.page?.nextCursor || got.nextCursor) {
      throw new HostError('unsure', 'orca worker-list did not tell all workers: more than one page, or none');
    }
    return got.workers.map((row: Json) => {
      // `<repo-id>::<path>`; a released row has it in `projection` only
      const workspace = String(row.resource?.worktreeId ?? row.projection?.workspace?.id ?? '').split('::')[1];
      if (!row.dispatchId || !workspace) throw new HostError('unsure', `orca worker-list has a worker without its worktree: ${JSON.stringify(row).slice(0, 200)}`);
      return { id: row.dispatchId, workspace, terminal: row.agentTerminalHandle, ...(ended(row.workerState) ? { end: ended(row.workerState) } : {}) };
    });
  }

  const show = (agent: string, once = false) => call(['orchestration', 'worker-show', '--dispatch', agent], { again: true, once });

  const stop = async (agent: string, { once = false } = {}) => {
    await change(['orchestration', 'worker-stop', '--dispatch', agent], undefined, { once });
  };

  return {
    words: {
      finish: 'Finish as your Orca preamble says: send `worker_done` once, then end your turn with your reply line.',
      ask: 'Do not use the `ask` command of your Orca preamble.',
    },

    async missing() {
      const answer = await attempt(['status']);
      if ('error' in answer) {
        return answer.error.message.includes('program not found') ? 'the program `orca` is not on PATH' : `Orca does not answer (${answer.error.message})`;
      }
      return answer.result.runtime?.reachable ? undefined : 'Orca is not running';
    },

    async workspaceCreate({ repo, name, base, branch, parent, comment }) {
      await ensureRepo(repo);
      // with no number of its own: Orca takes one here only for a request it already knows. After a lost answer the caller looks
      // for the workspace by its path.
      const got = await call([
        'worktree', 'create', '--repo', `path:${repo}`, '--name', name, '--base-branch', base, '--setup', 'skip', '--comment', comment,
        ...(branch ? ['--branch', branch] : []),
        ...(parent ? ['--parent-worktree', `path:${parent}`] : ['--no-parent']),
      ], { again: false });
      const row = got.worktree;
      if (!row?.id || !row.path) throw new HostError('unsure', 'orca worktree create named no worktree');
      await closeTerminals(row.path);
      return { id: row.id, path: row.path, branch: row.branch, head: row.head };
    },

    async workspaceAt(path) {
      // of all repositories: the checkout the work is in may be a worktree, which `--repo` does not take
      const got = await call(['worktree', 'list', '--limit', String(PAGE)], READ);
      if (!Array.isArray(got.worktrees) || got.truncated) throw new HostError('unsure', 'orca worktree list did not tell all worktrees');
      // not by its name: Orca gives a taken one `-2`
      const id: string | undefined = (got.worktrees as Json[]).find((row) => samePath(String(row.path), path))?.id;
      if (id) await closeTerminals(path);
      return id;
    },

    async workspaceRemove(id) {
      const got = await call(['worktree', 'rm', '--worktree', `id:${id}`, '--delete-branch'], { again: false });
      return { branchDeleted: got.branchDeleted === true };
    },

    terminals,

    async hideProject(path) {
      const { repos = [] } = await call(['repo', 'list'], READ);
      const found = (repos as Json[]).find((repo) => samePath(String(repo.path), path));
      // hiding one twice does no harm
      if (found) await call(['repo', 'hide', '--repo', `id:${found.id}`], READ);
      return !!found;
    },

    async open(session, objective) {
      if (!session) {
        const terminal = await newTerminal();
        const got = await send({ orca_run: '', terminal }, ['orchestration', 'run-create', '--objective', objective]);
        if (!got.runId) throw new HostError('unsure', 'orca run-create named no run');
        return { orca_run: got.runId, terminal };
      }
      const terminal = (await terminalGone(session.terminal)) ? await newTerminal() : session.terminal;
      // safe to repeat; it lets go of every other run of this terminal, which is why no thread shares a sender
      await send({ ...session, terminal }, ['orchestration', 'run-use', '--id', session.orca_run]);
      return { orca_run: session.orca_run, terminal };
    },

    async close(session) {
      if ((await agents(session)).some((agent) => !agent.end)) return false;
      try {
        await call(['terminal', 'close', '--terminal', session.terminal], READ);
      } catch (error) {
        if (!(error instanceof HostError && error.kind === 'refused' && GONE.test(error.message))) throw error;
      }
      return true;
    },

    async start(session, { request, brief, workspace, agent, model, title }) {
      const got = await send(
        session,
        ['orchestration', 'worker-start', '--spec-file', brief, '--run', session.orca_run, '--agent', agent, '--model', model,
          '--worktree', `path:${workspace}`, '--task-title', title],
        uuid(request),
        { discover: true },
      );
      const id = find(got, 'dispatchId');
      if (!id) throw new HostError('unsure', 'orca worker-start named no dispatch');
      return id;
    },

    async look(agent) {
      const got = await show(agent);
      const end = ended(got.state);
      return {
        ...(end ? { end } : {}),
        exited: got.liveness === 'exited',
        idle: got.activity === 'idle',
        waiting: waits(got),
        ...(got.lastActivity ? { lastActivity: got.lastActivity } : {}),
      };
    },

    async read(agent) {
      let messages: Json[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < 50; page++) {
        let got: Json;
        try {
          got = await call(
            ['orchestration', 'worker-read', '--dispatch', agent, '--source', 'transcript', '--limit', '200', ...(cursor ? ['--cursor', cursor] : [])],
            READ,
          );
        } catch (error) {
          if (!cursor || !(error as Error).message.includes('source_changed')) throw error;
          // the cursor and what was read belong to the old source
          messages = [];
          cursor = undefined;
          continue;
        }
        const batch: Json[] = got.transcript?.messages ?? [];
        messages = messages.concat(batch);
        const next = find(got, 'nextCursor') ?? find(got, 'cursor');
        if (!batch.length || got.transcript?.limited === false || !next || next === cursor) break;
        cursor = next;
      }
      const replies: Reply[] = [];
      let text: string | undefined;
      const heard: Transcript['heard'] = [];
      for (const message of messages) {
        for (const block of message.blocks ?? []) {
          if (block.type === 'tool-result') heard.push({ id: message.id, text: String(block.output) });
          if (block.type !== 'text' || typeof block.text !== 'string' || !block.text.trim()) continue;
          if (message.role !== 'assistant') heard.push({ id: message.id, text: block.text });
          else {
            text = block.text;
            for (const line of block.text.split('\n')) {
              const reply = replyOf(line);
              if (reply) replies.push({ ...reply, id: message.id });
            }
          }
        }
      }
      return { replies, ...(text ? { text } : {}), heard };
    },

    async followUp(session, agent, { subject, file, request }) {
      const got = await send(session, ['orchestration', 'send', '--to', `dispatch:${agent}`, '--subject', subject, '--body-file', file], uuid(request));
      const id = find(got, 'dispatchId');
      const chat = ({ follow_up: 'there', reopened: 'reopened', started_fresh: 'new' } as const)[find(got, 'delivery') as 'reopened'];
      // without both, the message is mail that nobody may ever read
      if (!chat || !id || id === agent) throw new HostError('refused', `orca did not take the follow-up to ${agent}: ${JSON.stringify(got).slice(0, 200)}`);
      return { agent: id, chat };
    },

    agents,

    async questions(session) {
      // `inbox` marks nothing read: a check that takes a question tells its worker to decide alone
      const got = await call(['orchestration', 'inbox', '--run', session.orca_run, '--full', '--limit', String(PAGE)], READ);
      const messages: Json[] = got.messages;
      if (!Array.isArray(messages) || messages.length >= PAGE) return undefined;
      return messages
        .filter((m) => m.type === 'question' || m.type === 'escalation')
        .map((m): Question => {
          let payload: Json = {};
          try {
            payload = JSON.parse(m.payload) ?? {};
          } catch {
            // no payload that can be read
          }
          const prompt = payload.approvalId ?? payload.approval?.approvalId;
          const until = payload.continuesAt ?? payload.resetsAt;
          return {
            id: m.id,
            agent: payload.dispatchId ?? String(m.from_handle).replace('dispatch:', ''),
            text: m.body,
            since: m.created_at,
            // a question is threaded on itself, so only another's message in its thread answers it
            answered: messages.some((r) => r.thread_id === m.id && r.id !== m.id && r.from_handle !== m.from_handle),
            asks: m.type === 'question',
            ...(prompt ? { prompt } : {}),
            ...(until ? { until: String(until) } : {}),
          };
        });
    },

    async answer(session, question, file, request) {
      await send(session, ['orchestration', 'reply', '--id', question, '--body-file', file], uuid(request));
    },

    async deny(session, agent, prompt, reason) {
      await send(session, ['orchestration', 'deny', '--dispatch', agent, '--prompt', prompt, '--reason', reason]);
    },

    stop,

    async release(agent, { once = false } = {}) {
      // Orca refuses the release of a worker that is not settled
      if (!ended((await show(agent, once)).state)) await stop(agent, { once });
      await change(['orchestration', 'worker-release', '--dispatch', agent], undefined, { once });
    },

    async limits() {
      return undefined;
    },
  };
}
