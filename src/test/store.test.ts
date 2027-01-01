// What the daemon keeps of a thread: where it is, the thread's file, and the events that are only ever added to.
//
// Control, with no key compared on an event: events = 2, want 1
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { addEvent, daemonHome, planFolder, readEvents, readThread, requestsFolder, threadFolder, writeThread } from '../daemon/store.ts';

function toy(t: TestContext): string {
  const dir = mkdtempSync(join(tmpdir(), 'apex-store-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  return dir;
}

test('all files are under one folder, and two projects of one name do not meet', () => {
  const home = daemonHome({ APEX_DAEMON_HOME: join(tmpdir(), 'h') });
  assert.equal(home, join(tmpdir(), 'h'));
  assert.equal(daemonHome({}), join(homedir(), '.apex-daemon'));
  assert.equal(requestsFolder(home), join(home, 'requests'));
  const one = threadFolder(home, join(tmpdir(), 'a', 'app'), 't1');
  const other = threadFolder(home, join(tmpdir(), 'b', 'app'), 't1');
  assert.notEqual(one, other);
  assert.match(one.slice(home.length), /^[\\/]app-[0-9a-f]+[\\/]threads[\\/]t1$/);
  assert.equal(planFolder(home, join(tmpdir(), 'a', 'app'), 't1'), join(one, '..', '..', 'plans', 't1'));
  for (const id of ['..', '.', 'a/b', 'a\\b', '']) assert.throws(() => threadFolder(home, tmpdir(), id), /thread id/, id);
});

test('the file of a thread holds what was written last, with its schema', async (t) => {
  const folder = join(toy(t), 'threads', 't1');
  assert.equal(await readThread(folder), undefined);
  await writeThread(folder, { title: 'a' });
  await writeThread(folder, { title: 'b' });
  assert.deepEqual(await readThread(folder), { schema: 1, title: 'b' });
  assert.deepEqual(readdirSync(folder), ['thread.json'], 'nothing left beside');
});

test('an event has the fields of Marshal Factory, and one whose key is there is not added again', async (t) => {
  const folder = join(toy(t), 't1');
  const event = { type: 'answered', version: 1, source: 'daemon', idempotency_key: 'request-1', payload: { text: 'yes' } };
  const first = await addEvent(folder, event);
  const second = await addEvent(folder, event);
  let events = await readEvents(folder);
  assert.equal(events.length, 1, `events = ${events.length}, want 1`);
  assert.deepEqual([first, second], [true, false]);
  await addEvent(folder, { ...event, idempotency_key: 'request-2' });
  events = await readEvents(folder);
  const { created_at, ...last } = events[1]!;
  assert.deepEqual(last, { ...event, idempotency_key: 'request-2', seq: 2, stream: 't1', stream_version: 2 });
  assert.equal(new Date(created_at).toISOString(), created_at);
  assert.equal(readFileSync(join(folder, 'events.jsonl'), 'utf8').split('\n').length, 3, 'one line each, ended');
});

test('writers at once lose no event and give no number twice', async (t) => {
  const folder = join(toy(t), 't1');
  await Promise.all(
    [1, 2, 3, 4, 5].map((n) => addEvent(folder, { type: 'x', version: 1, source: 'test', idempotency_key: `k${n}`, payload: {} })),
  );
  assert.deepEqual((await readEvents(folder)).map((e) => e.seq), [1, 2, 3, 4, 5]);
});
