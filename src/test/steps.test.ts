// What one judging command printed comes back whole, whatever else runs in the same repository.
//
// Seen red with one file for every call in the folder: `plan of the first thread = T3, want T1`
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { judging, once, type Command, type Entry } from '../build/steps.ts';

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
        if (ms && ++polls === 2) end?.(0);
      },
    });
    const got = await judge.step(words).then((answer) => (answer.result.ok ? 'its result' : 'another'), (error: Error) => error.message);
    assert.equal(got, 'its result', `step asked again after three hours = ${got.replace(/^.*(did not)/, '$1')}, want its result`);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});
