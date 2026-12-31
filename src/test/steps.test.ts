// What one judging command printed comes back whole, whatever else runs in the same repository.
//
// Seen red with one file for every call in the folder: `plan of the first thread = T3, want T1`
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { once, type Command } from '../build/steps.ts';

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
