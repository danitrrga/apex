// What one judging command printed comes back whole, whatever else runs in the same repository.
//
// Seen red with one file for every call in the folder: `plan of the first thread = T3, want T1`
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { test } from 'node:test';
import { judging, once, type Command, type Entry } from '../build/steps.ts';
import { stepsIn } from '../daemon/driver.ts';
import { hold, isHeld, type Lock } from '../system/locks.ts';
import { findPython, run } from '../system/programs.ts';

test('two commands asked at once in one folder each get their own answer', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'apex-steps-'));
  try {
    const both = Promise.withResolvers<null>();
    let asked = 0;
    // both have printed before the first of them is read
    const command: Command = async (words, files) => {
      writeFileSync(files.stdout, JSON.stringify({ task: words[0] }));
      writeFileSync(files.stderr, '');
      if (++asked === 2) both.resolve(null);
      return { pid: 1, ended: both.promise.then(() => 0) };
    };
    const [first, second] = await Promise.all([once(command, ['T1'], folder), once(command, ['T3'], folder)]);
    assert.equal(first.result?.task, 'T1', `plan of the first thread = ${first.result?.task}, want T1`);
    assert.equal(second.result?.task, 'T3');
    assert.deepEqual(readdirSync(folder), [], 'what was read is still there');
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('a step that is asked again has its two hours from then', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'apex-steps-'));
  try {
    const words = ['wave', 'merge', '--part-dir', 'p', '--run', 'r', '--update'];
    // written down by a driver that was cut three hours ago
    const journal: Entry[] = [{ words, after: 0, had: [], at: 0 }];
    let time = 3 * 60 * 60 * 1000;
    let end: ((code: number) => void) | undefined;
    const command: Command = async (_words, files) => {
      writeFileSync(files.stdout, JSON.stringify({ ok: true }));
      writeFileSync(files.stderr, '');
      return { pid: 1, ended: new Promise<number>((done) => void (end = done)) };
    };
    let polls = 0;
    const judge = judging({
      command, folder, checkout: folder, endMerge: async () => {}, journal, save: async () => {}, meanwhile: async () => {},
      now: () => time,
      sleep: async (ms) => {
        time += ms;
        // it is still at work when the time is first looked at
        if (ms && end && ++polls === 2) end(0);
      },
    });
    const got = await judge.step(words).then((answer) => (answer.result.ok ? 'its result' : 'another'), (error: Error) => error.message);
    assert.equal(got, 'its result', `step asked again after three hours = ${got.replace(/^.*(did not)/, '$1')}, want its result`);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('a step whose lock is not there yet is waited for', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'apex-steps-'));
  try {
    const words = ['wave', 'merge', '--part-dir', 'p', '--run', 'r', '--update'];
    const journal: Entry[] = [{ words, after: 0, had: [], at: 0 }];
    let asked = 0;
    let looks = 0;
    let lock: Lock | undefined;
    const judge = judging({
      command: async () => {
        asked++;
        throw new Error('asked again');
      },
      folder, checkout: folder, endMerge: async () => {}, journal, save: async () => {}, meanwhile: async () => {}, now: () => looks * 1000,
      // the step of the driver that was cut comes up late, writes its result and ends
      sleep: async () => {
        looks++;
        if (looks === 3) {
          mkdirSync(join(folder, 'out'), { recursive: true });
          lock = await hold(join(folder, 'out', '0.lock'), 0);
        }
        if (looks !== 20) return;
        writeFileSync(join(folder, '1-integrate.json'), JSON.stringify({ exit: 0, args: { update: true }, result: { ok: true } }));
        lock!.close();
      },
    });
    assert.deepEqual(await judge.step(words), { code: 0, result: { ok: true } });
    assert.equal(asked, 0);
  } finally {
    rmSync(folder, { recursive: true, force: true, maxRetries: 10 });
  }
});

test('a step is told the file of its lock', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'apex-steps-'));
  try {
    const script = join(folder, 'apex.mjs');
    writeFileSync(script, 'process.stdout.write(String(process.env.APEX_STEP_LOCK));');
    const files = { stdout: join(folder, 'out'), stderr: join(folder, 'err'), lock: join(folder, 'step.lock') };
    await (await stepsIn(process.execPath, script, folder)(['wave'], files)).ended;
    assert.equal(readFileSync(files.stdout, 'utf8'), files.lock);
  } finally {
    rmSync(folder, { recursive: true, force: true, maxRetries: 10 });
  }
});

test('`apex wave` holds the lock it is given to the end of its process, and tells nothing it starts', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'apex-steps-'));
  try {
    const python = await findPython();
    assert.ok(python, 'python is not installed');
    const lock = join(folder, 'step.lock');
    const code = 'import os, sys; sys.path.insert(0, sys.argv[1]); from apex import sysutil; from apex.commands import wave; ' +
      'wave.main(["nothing"]); print(sysutil.is_held(sys.argv[2]), os.environ.get("APEX_STEP_LOCK"))';
    const env = { ...process.env, APEX_STEP_LOCK: lock, PYTHONDONTWRITEBYTECODE: '1' };
    const ran = await run(python, ['-c', code, resolve(import.meta.dirname, '../../lib'), lock], { env });
    assert.equal(ran.stdout.trim(), 'True None', `held while the step runs, and what it starts is told = ${ran.stdout.trim()}, want True None`);
    assert.equal(existsSync(lock) && isHeld(lock), false, 'free once the process ended');
  } finally {
    rmSync(folder, { recursive: true, force: true, maxRetries: 10 });
  }
});
