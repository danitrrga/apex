// The lock that Python takes too (trial 2 of the plan): a small SQLite file held by BEGIN EXCLUSIVE.
//
// Controls: with a plain BEGIN: '306' !== '600'; with every error read as busy: Missing expected exception
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { Worker } from 'node:worker_threads';
import { hold, isHeld } from '../../system/locks.ts';
import { isAlive, startApart } from '../../system/processes.ts';
import { findPython, run } from '../../system/programs.ts';

async function until(what: string, is: () => boolean): Promise<void> {
  for (let n = 0; !is(); n++) {
    assert.ok(n < 2000, `still not: ${what}`);
    await pause(10);
  }
}

function toy(t: TestContext): string {
  const dir = mkdtempSync(join(tmpdir(), 'apex-locks-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  return dir;
}

test('a held lock is busy to everybody else until it is closed', async (t) => {
  const path = join(toy(t), 'a.db');
  assert.equal(isHeld(path), undefined, 'no file');
  assert.equal(existsSync(path), false, 'asking makes no file');
  const first = await hold(path, 0);
  assert.equal(isHeld(path), true);
  await assert.rejects(hold(path, 0), { name: 'TimeoutError' });
  await assert.rejects(hold(path, 50), { name: 'TimeoutError' });
  const waiting = hold(path);
  first.close();
  (await waiting).close();
  assert.equal(isHeld(path), false);
});

// Seen red: ERR_INVALID_STATE: database is not open
test('a second close of a lock does nothing', async (t) => {
  const lock = await hold(join(toy(t), 'a.db'), 0);
  lock.close();
  lock.close();
});

test('a lock that cannot be asked is an error, never free', async (t) => {
  const path = join(toy(t), 'not-a-database');
  writeFileSync(path, 'x'.repeat(4096));
  assert.throws(() => isHeld(path), /not a database/);
  await assert.rejects(hold(path, 0), /not a database/);
});

// Another reader, on a thread of its own since isHeld does not give this one back: it takes the lock and lets go 50 ms after
// the question begins.
// Seen red: a reader that lets go at once is not a holder: true !== false
const READER = `const { workerData: [path, asked] } = require('node:worker_threads');
const { DatabaseSync } = require('node:sqlite');
const db = new DatabaseSync(path);
db.exec('BEGIN EXCLUSIVE');
Atomics.store(asked, 0, 1);
Atomics.notify(asked, 0);
Atomics.wait(asked, 0, 1);
Atomics.wait(asked, 0, 2, 50);
db.close();
`;

test('a reader that holds the lock for an instant is not a holder', async (t) => {
  const path = join(toy(t), 'a.db');
  const asked = new Int32Array(new SharedArrayBuffer(4));
  const reader = new Worker(READER, { eval: true, workerData: [path, asked] });
  const ended = new Promise((resolve, reject) => reader.once('exit', resolve).once('error', reject));
  assert.notEqual(Atomics.wait(asked, 0, 0, 20_000), 'timed-out', 'the reader never took the lock');
  Atomics.store(asked, 0, 2);
  Atomics.notify(asked, 0);
  assert.equal(isHeld(path), false, 'a reader that lets go at once is not a holder');
  await ended;
});

// holds the lock and writes `ready`, or says that it is busy
const PY_HOLD = `import sqlite3, sys, time
con = sqlite3.connect(sys.argv[1], timeout=0)
con.execute('BEGIN EXCLUSIVE')
open(sys.argv[2], 'w').close()
time.sleep(30)
`;
const PY_ASK = `import sqlite3, sys
con = sqlite3.connect(sys.argv[1], timeout=0)
try:
    con.execute('BEGIN EXCLUSIVE')
    print('free')
except sqlite3.OperationalError as e:
    print(e)
`;
const PY_ADD = `import sqlite3, sys
for n in range(int(sys.argv[3])):
    con = sqlite3.connect(sys.argv[1], timeout=60)
    con.execute('BEGIN EXCLUSIVE')
    with open(sys.argv[2]) as f:
        count = int(f.read())
    with open(sys.argv[2], 'w') as f:
        f.write(str(count + 1))
    con.close()
`;

test('trial 2: Python and Node hold one lock, and it is free when its holder dies', async (t) => {
  const python = await findPython('import sqlite3');
  if (!python) return t.skip('python with sqlite3 is not installed');
  const dir = toy(t);
  const path = join(dir, 'a.db');

  const mine = await hold(path, 0);
  const seen = (await run(python, ['-c', PY_ASK, path])).stdout.trim();
  mine.close();
  assert.equal(seen, 'database is locked');

  const ready = join(dir, 'ready');
  const holder = await startApart(python, ['-c', PY_HOLD, path, ready]);
  await until('Python holds it', () => existsSync(ready));
  const held = isHeld(path);
  process.kill(holder, 'SIGKILL');
  await until('the holder is dead', () => !isAlive(holder));
  await until('the lock is free', () => !isHeld(path));
  console.log(`trial 2 on ${process.platform}: Node saw Python's lock held=${held}, free after the kill`);
  assert.equal(held, true);
});

test('trial 2: two programs of each language add to one number 600 times and get 600', async (t) => {
  const python = await findPython('import sqlite3');
  if (!python) return t.skip('python with sqlite3 is not installed');
  const dir = toy(t);
  const [path, number, script] = [join(dir, 'a.db'), join(dir, 'number'), join(dir, 'add.mjs')];
  writeFileSync(number, '0');
  writeFileSync(
    script,
    `import { readFileSync, writeFileSync } from 'node:fs';
import { hold } from ${JSON.stringify(pathToFileURL(join(import.meta.dirname, '../../system/locks.ts')).href)};
const [path, number, times] = process.argv.slice(2);
for (let n = 0; n < Number(times); n++) {
  const lock = await hold(path, 60000);
  writeFileSync(number, String(Number(readFileSync(number, 'utf8')) + 1));
  lock.close();
}
`,
  );
  const args = [path, number, '150'];
  const all = await Promise.all([
    run(process.execPath, [script, ...args]),
    run(process.execPath, [script, ...args]),
    run(python, ['-c', PY_ADD, ...args]),
    run(python, ['-c', PY_ADD, ...args]),
  ]);
  assert.deepEqual(all.map((one) => one.code), [0, 0, 0, 0], all.map((one) => one.stderr).join(''));
  console.log(`trial 2 on ${process.platform}: 600 additions gave ${readFileSync(number, 'utf8')}`);
  assert.equal(readFileSync(number, 'utf8'), '600');
});
