// The rules about calls to Orca, by their numbers in the table "Rules learnt about Orca and Windows" (research/ts-1), against a
// toy that answers as Orca 1.4.321 did. A rule without a case is a failure.
//
// Controls, each seen red with the rule broken in src/orca/orca.ts:
//   a new number for the call made again after a time-out: `workers started = 2, want 1`
//   a release with no stop before it: `worker-release failed (exit 1): dispatch_inactive`
//   the session variables kept: `consumer_fenced: the call carried ORCA_AGENT_SESSION_ID`
//   a missing program taken for the end: `orca repo add: program not found on PATH: orca`
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { HostError, type Session } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { commandOf, ToyOrca, type Fault } from './toys/orca.ts';

const HOME = '/toy/home';
const OWED = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 22, 31];
const UUID = '11111111-2222-4333-8444-555555555555';
const UUID2 = '66666666-7777-4888-8999-000000000000';
const UUID3 = '99999999-aaaa-4bbb-8ccc-dddddddddddd';

function world(env: NodeJS.ProcessEnv = {}) {
  const orca = new ToyOrca();
  const host = orcaHost({ run: orca.run, now: orca.now, sleep: orca.sleep, home: HOME, env });
  return { orca, host };
}

const start = (session: Session, request = UUID) =>
  [session, { request, brief: '/toy/brief.md', workspace: '/toy/workspaces/a', agent: 'claude', model: 'sonnet', title: 'T1' }] as const;

/** A thread with its sender and one worker. */
async function working() {
  const { orca, host } = world();
  const session = await host.open(undefined, 'a thread');
  const agent = await host.start(...start(session));
  return { orca, host, session, agent };
}

const kind = (want: HostError['kind'], text = /./) => (error: unknown) => {
  assert.ok(error instanceof HostError, `${error}`);
  assert.equal(error.kind, want, error.message);
  assert.match(error.message, text);
  return true;
};

const CASES: [rules: number[], name: string, check: () => Promise<void>][] = [
  [[1, 16], 'no call carries the session variables, so the run answers in its own name', async () => {
    const env = { ORCA_AGENT_SESSION_ID: 'a', ORCA_AGENT_SESSION_SPAWN_TOKEN: 'b', ORCA_STRUCTURED_SESSION: '1', orca_terminal_handle: 't', PATH: '/bin' };
    const { orca, host } = world(env);
    const session = await host.open(undefined, 'a thread');
    const agent = await host.start(...start(session));
    const question = orca.asks(agent, 'which one?');
    await host.answer(session, question, '/toy/answer.md', UUID2);
    assert.ok(orca.answered(question));
    for (const call of orca.calls) assert.deepEqual(Object.keys(call.env), ['PATH']);
  }],
  [[2], 'each call has a limit of 120 s', async () => {
    const { orca } = await working();
    assert.deepEqual([...new Set(orca.calls.map((call) => call.timeoutMs))], [120_000]);
  }],
  [[3], 'a start names the worktree by its path and no flag that would make one', async () => {
    const { orca } = await working();
    const args = orca.calls.find((call) => commandOf(call.args) === 'orchestration worker-start')!.args;
    assert.equal(args[args.indexOf('--worktree') + 1], 'path:/toy/workspaces/a');
    for (const flag of ['--name', '--repo', '--base-branch', '--display-name', '--comment', '--setup']) assert.ok(!args.includes(flag), flag);
  }],
  [[4], 'a worktree not discovered yet is asked for again, for 60 s', async () => {
    const { orca, host } = world();
    orca.undiscovered = 3; // the sender's terminal
    const session = await host.open(undefined, 'a thread');
    orca.undiscovered = 3;
    await host.start(...start(session));
    assert.equal(orca.workers.length, 1);
    orca.undiscovered = 1000;
    const since = orca.time;
    await assert.rejects(host.start(...start(session, UUID2)), kind('refused', /selector_not_found/));
    assert.ok(orca.time - since >= 60_000 && orca.time - since < 70_000, `waited ${orca.time - since} ms`);
  }],
  [[5], 'a start whose answer was lost is made again with the same number', async () => {
    for (const fault of ['lost', 'dead'] satisfies Fault[]) {
      const { orca, host } = world();
      const session = await host.open(undefined, 'a thread');
      orca.fail('orchestration worker-start', fault);
      const agent = await host.start(...start(session));
      assert.equal(orca.workers.length, 1, `workers started = ${orca.workers.length}, want 1`);
      assert.equal(agent, orca.workers[0]!.dispatch);
      assert.equal(orca.count('orchestration worker-start'), 2);
    }
  }],
  [[5], 'a terminal whose answer was lost is looked for, not made twice', async () => {
    const { orca, host } = world();
    orca.fail('terminal create', 'lost');
    const session = await host.open(undefined, 'a thread');
    assert.equal(orca.terminals.size, 1);
    assert.ok(orca.terminals.has(session.terminal));
  }],
  [[6], 'an outcome that is not known is not a no', async () => {
    const { orca, host, session, agent } = await working();
    for (const result of [{ state: 'outcome_unknown', lastError: 'no answer' }, { state: 'failed', lastError: 'never ready', residualResources: ['terminal term_9'] }]) {
      orca.fail('orchestration worker-start', { result });
      await assert.rejects(host.start(...start(session, UUID2)), kind('unsure'));
    }
    orca.fail('orchestration worker-start', { result: { state: 'failed', lastError: 'no such model' } });
    await assert.rejects(host.start(...start(session, UUID2)), kind('refused', /no such model/));
    orca.stopUnknown = true;
    await assert.rejects(host.release(agent), kind('unsure', /stop_unknown/));
    assert.equal(orca.count('orchestration worker-release'), 0, 'released a worker whose stop is not confirmed');
  }],
  [[7], 'an error with null fields stays an error of the host', async () => {
    const { orca, host, agent } = await working();
    orca.fail('orchestration worker-show', { code: 'internal', message: null as unknown as string });
    await assert.rejects(host.look(agent), kind('refused'));
  }],
  [[8], 'a fault that passes is waited for 300 s, then the host is down; an ending run asks once', async () => {
    for (const fault of ['restarting', 'lost', 'missing'] satisfies Fault[]) {
      const { orca, host, agent } = await working();
      orca.fail('orchestration worker-show', fault, fault, fault);
      assert.equal((await host.look(agent)).end, undefined, fault);
      orca.fail('orchestration worker-show', ...Array<Fault>(100).fill(fault));
      const since = orca.time;
      await assert.rejects(host.look(agent), kind('down'));
      assert.ok(orca.time - since >= 300_000 && orca.time - since <= 330_000, `${fault}: waited ${orca.time - since} ms`);
      orca.faults.clear();
      orca.fail('orchestration worker-stop', fault);
      const asked = orca.time;
      await assert.rejects(host.stop(agent, { once: true }), kind('down'));
      assert.equal(orca.count('orchestration worker-stop'), 1);
      assert.equal(orca.time, asked);
    }
  }],
  [[8], 'no program waits like a dead one for a call, and is told at once by the question whether Orca is there', async () => {
    const { orca, host } = world();
    // also the calls that take no number: with no program nothing was run, so asking again makes nothing twice
    orca.fail('repo add', 'missing');
    orca.fail('terminal create', 'missing', 'missing');
    orca.fail('orchestration run-create', 'missing', 'missing');
    await host.open(undefined, 'a thread');
    assert.deepEqual([orca.repos.length, orca.terminals.size, orca.runs.size], [1, 1, 1]);
    orca.fail('status', 'missing');
    const since = orca.time;
    assert.match((await host.missing())!, /orca.*PATH|PATH.*orca/);
    assert.equal(orca.time, since);
    assert.equal(await host.missing(), undefined);
  }],
  [[9], 'the list of a run’s workers is whole or not told', async () => {
    const { orca, host, session, agent } = await working();
    orca.settles(agent);
    await host.release(agent);
    const second = await host.start(...start(session, UUID2));
    assert.deepEqual(
      (await host.agents(session)).map((a) => [a.id, a.workspace, a.end]),
      [[second, '/toy/workspaces/a', undefined], [agent, '/toy/workspaces/a', 'succeeded']],
    );
    orca.pageSize = 1;
    await assert.rejects(host.agents(session), kind('unsure', /page/));
  }],
  [[10], 'the sender is made in the home folder, and is closed only when no agent of its run is live', async () => {
    const { orca, host, session, agent } = await working();
    assert.equal(orca.terminals.get(session.terminal)!.worktree, HOME);
    assert.equal(await host.close(session), false);
    assert.ok(orca.terminals.get(session.terminal)!.open);
    orca.settles(agent);
    assert.equal(await host.close(session), true);
    assert.ok(!orca.terminals.get(session.terminal)!.open);
  }],
  [[11], 'a terminal is gone only when Orca says so', async () => {
    const { orca, host, session } = await working();
    orca.terminals.get(session.terminal)!.orphaned = true;
    assert.equal((await host.open(session, 'a thread')).terminal, session.terminal);
    orca.fail('terminal show', ...Array<Fault>(100).fill('restarting'));
    await assert.rejects(host.open(session, 'a thread'), kind('down'));
    assert.equal(orca.terminals.size, 1);
    orca.faults.clear();
    for (const end of [() => orca.closeTerminal(session.terminal), () => orca.terminals.delete(session.terminal)]) {
      end();
      const next = await host.open(session, 'a thread');
      assert.notEqual(next.terminal, session.terminal);
      assert.equal(next.orca_run, session.orca_run);
      assert.equal(orca.runs.get(session.orca_run), next.terminal);
    }
  }],
  [[12], 'a sender that lost its run says so, and takes it up again', async () => {
    const { orca, host, session } = await working();
    orca.runs.set(session.orca_run, undefined);
    await assert.rejects(host.start(...start(session, UUID2)), kind('sender'));
    const next = await host.open(session, 'a thread');
    await host.start(...start(next, UUID2));
    assert.equal(orca.workers.length, 2);
  }],
  [[13], 'reading the questions takes no mail, and a full page is not “no question”', async () => {
    const { orca, host, session, agent } = await working();
    const question = orca.asks(agent, 'which one?');
    orca.asks(agent, 'out of credit', 'escalation', { continuesAt: '1970-01-01T10:00:00Z' });
    const [first, second] = (await host.questions(session))!;
    assert.deepEqual([first!.id, first!.agent, first!.text, first!.asks, first!.answered], [question, agent, 'which one?', true, false]);
    assert.deepEqual([second!.asks, second!.until], [false, '1970-01-01T10:00:00Z']);
    assert.equal(orca.count('orchestration check'), 0);
    await host.answer(session, question, '/toy/answer.md', UUID2);
    assert.equal((await host.questions(session))![0]!.answered, true);
    for (let i = 0; i < 500; i++) orca.asks(agent, 'again?');
    assert.equal(await host.questions(session), undefined);
  }],
  [[15], 'a follow-up has no type, so a run’s terminal never sends an escalation', async () => {
    const { orca, host, session, agent } = await working();
    orca.settles(agent);
    const sent = await host.followUp(session, agent, { subject: 'the answer', file: '/toy/answer.md', request: UUID2 });
    assert.equal(sent.chat, 'there');
    assert.ok(!orca.calls.some((call) => call.args.includes('--type')));
    orca.settles(sent.agent);
    await host.release(sent.agent);
    orca.fail('orchestration send', 'lost');
    const again = await host.followUp(session, sent.agent, { subject: 'more', file: '/toy/more.md', request: UUID3 });
    assert.equal(again.chat, 'reopened');
    assert.equal(orca.workers.length, 3, `workers = ${orca.workers.length}, want 3: the follow-up was made twice`);
    orca.fail('orchestration send', { result: { delivery: 'started_fresh', dispatchId: 'ctx_new' } });
    await assert.rejects(host.followUp(session, again.agent, { subject: 's', file: '/toy/more.md', request: UUID2 }), kind('refused'));
  }],
  [[17], 'a number that is no UUID is refused before anything is sent', async () => {
    const { orca, host, session, agent } = await working();
    const calls = orca.calls.length;
    await assert.rejects(host.start(...start(session, 'retry-1')), /UUID/);
    await assert.rejects(host.followUp(session, agent, { subject: 's', file: '/toy/a.md', request: '' }), /UUID/);
    await assert.rejects(host.answer(session, 'msg_1', '/toy/a.md', '1'), /UUID/);
    assert.equal(orca.calls.length, calls);
  }],
  [[22], 'a worker that is not settled is stopped before it is released', async () => {
    const { orca, host, agent } = await working();
    await host.release(agent);
    assert.ok(orca.workers[0]!.released);
    assert.equal(orca.count('orchestration worker-stop'), 1);
    await host.release(agent);
    assert.equal(orca.count('orchestration worker-stop'), 1);
  }],
  [[31], 'the transcript is read to its end, and each reply line is given in order', async () => {
    const { orca, host, agent } = await working();
    orca.readPage = 1;
    orca.sourceChanges = 1;
    orca.says(agent, 'done /toy/w/.apex-agent/r/T1/report.json commits=1', 'question /toy/w/.apex-agent/r/T1/report.json commits=2', 'Now I close.');
    orca.worker(agent).transcript.push({ role: 'user', blocks: [{ type: 'text', text: 'No one coordinates Run run_1 now' }] });
    orca.worker(agent).transcript.push({ role: 'assistant', blocks: [{ type: 'tool-call', name: 'ask', input: { q: 'mine' } }, { type: 'tool-result', output: 'what the tool said' }] });
    const read = await host.read(agent);
    assert.deepEqual(read.replies.map((r) => r.commits), [1, 2]);
    const { id, ...last } = read.replies.at(-1)!;
    assert.deepEqual(last, { word: 'question', path: '/toy/w/.apex-agent/r/T1/report.json', commits: 2,
      line: 'question /toy/w/.apex-agent/r/T1/report.json commits=2' });
    assert.notEqual(id, read.replies[0]!.id);
    assert.equal(read.text, 'Now I close.');
    assert.deepEqual(read.heard.map((h) => h.text), ['No one coordinates Run run_1 now', 'what the tool said']);
    assert.equal(new Set([id, ...read.heard.map((h) => h.id)]).size, 3);
    orca.says(agent, 'reviewed C:\\a b\\report.json looked_at=1 findings=0');
    const { id: _, ...reviewed } = (await host.read(agent)).replies.at(-1)!;
    assert.deepEqual(reviewed, { word: 'reviewed', path: 'C:\\a b\\report.json', line: 'reviewed C:\\a b\\report.json looked_at=1 findings=0' });
  }],
];

for (const [rules, name, check] of CASES) test(`rule ${rules.join(', ')}: ${name}`, check);

test('every rule that is owed has a case', () => {
  const have = [...new Set(CASES.flatMap(([rules]) => rules))].sort((a, b) => a - b);
  console.log(`rules with a case: ${have.join(' ')}`);
  assert.deepEqual(have, OWED);
});

// Seen red with a number of its own on the call, as on the real Orca: refused, retry_not_replayable
test('a workspace whose answer was lost is made once, and is there by its path', async () => {
  const { orca, host } = world();
  orca.fail('worktree create', 'lost');
  const wanted = { repo: '/toy/repo', name: 'a', base: 'main', comment: 'c' };
  await assert.rejects(host.workspaceCreate(wanted), (error: HostError) => error.kind === 'unsure');
  assert.equal(orca.calls.filter((call) => commandOf(call.args) === 'worktree create').length, 1);
  assert.equal(await host.workspaceAt('/toy/workspaces/a'), 'repo0::/toy/workspaces/a');
});

// Seen red with the name asked for too: `id of the renamed workspace = undefined`; with no terminal closed:
// `terminals left in a workspace that was taken up again = 1, want 0`
test('a workspace that Orca renamed and whose answer was lost is known by its path, and its terminal is closed', async () => {
  const { orca, host } = world();
  const wanted = { repo: '/toy/repo', name: 'a', base: 'main', comment: 'c' };
  await host.workspaceCreate(wanted);
  orca.fail('worktree create', 'lost');
  await assert.rejects(host.workspaceCreate(wanted), (error: HostError) => error.kind === 'unsure');
  const id = await host.workspaceAt('/toy/workspaces/a-2');
  assert.equal(id, 'repo0::/toy/workspaces/a-2', `id of the renamed workspace = ${id}`);
  const left = [...orca.terminals.values()].filter((terminal) => terminal.open && terminal.worktree === '/toy/workspaces/a-2').length;
  assert.equal(left, 0, `terminals left in a workspace that was taken up again = ${left}, want 0`);
});

test('a workspace is made without its setup and removed without force, and its terminals are told', async () => {
  const { orca, host } = world();
  const made = await host.workspaceCreate({ repo: '/toy/repo', name: 'a', base: 'main', comment: 'c' });
  assert.equal(made.path, '/toy/workspaces/a');
  const child = await host.workspaceCreate({ repo: '/toy/repo', name: 'b', base: 'main', branch: 'apex/b', parent: made.path, comment: 'c' });
  const creates = orca.calls.filter((call) => commandOf(call.args) === 'worktree create').map((call) => call.args.join(' '));
  assert.match(creates[0]!, /--setup skip .*--no-parent/);
  assert.match(creates[1]!, /--branch apex\/b --parent-worktree path:\/toy\/workspaces\/a/);
  assert.deepEqual(orca.repos, ['/toy/repo']);
  const left = await host.terminals(made.path);
  assert.equal(left.length, 0, `terminals left in a new workspace = ${left.length}, want 0`);
  orca.terminals.set('term_x', { title: 'a tab', worktree: made.path, open: true });
  assert.deepEqual(await host.terminals(made.path), [{ id: 'term_x', title: 'a tab' }]);
  assert.equal(await host.workspaceAt(child.path), child.id);
  assert.equal(await host.workspaceAt('/toy/workspaces/z'), undefined);
  assert.deepEqual(await host.workspaceRemove(child.id), { branchDeleted: false });
  assert.ok(!orca.calls.some((call) => call.args.some((word) => word.endsWith('force'))));
});

test('a permission is refused with its reason', async () => {
  const { orca, host, session, agent } = await working();
  orca.asks(agent, 'may I?', 'escalation', { approval: { approvalId: 'appr_1' } });
  const [asked] = (await host.questions(session))!;
  assert.equal(asked!.prompt, 'appr_1');
  await host.deny(session, agent, asked!.prompt!, 'find another way, or ask');
  const args = orca.calls.at(-1)!.args;
  assert.equal(args[args.indexOf('--reason') + 1], 'find another way, or ask');
});

// Verbatim from Orca 1.4.321, with toy paths: what the toy is made from, read by the host as it came.
test('what the real Orca answered is read as it is', async () => {
  const answers: Record<string, string> = {
    'orchestration worker-show': '{"ok":true,"result":{"dispatchId":"ctx_1","taskId":"task_1","runId":"run_1","state":"ready","stage":"input_accepted","liveness":"live","activity":"working","lastActivity":"just now","terminal":"structworker_1","terminalState":"active","workspace":"r::/toy/a","waitingOnHuman":"unknown"}}',
    'orchestration worker-list': '{"id":"1","ok":true,"result":{"workers":[],"counts":{},"page":{"limit":100,"total":0,"hasMore":false,"nextCursor":null},"scope":{"run":"run_1","source":"flag"}},"_meta":{"runtimeId":"x"}}',
  };
  const host = orcaHost({ run: async (args) => ({ code: 0, stdout: answers[commandOf(args)]!, stderr: '' }), env: {}, home: HOME });
  assert.deepEqual(await host.look('ctx_1'), { exited: false, idle: false, waiting: true, lastActivity: 'just now' });
  assert.deepEqual(await host.agents({ orca_run: 'run_1', terminal: 'term_1' }), []);
});
