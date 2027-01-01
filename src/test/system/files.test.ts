// Rows 45 and 46 of the map, a write that is cut, and a file for its user alone.
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { pathToFileURL } from 'node:url';
import { appendLine, readText, retried, writePrivate, writeWhole } from '../../system/files.ts';
import { run } from '../../system/programs.ts';

const FILES = JSON.stringify(pathToFileURL(join(import.meta.dirname, '../../system/files.ts')).href);
const WINDOWS = process.platform === 'win32';

function toy(t: TestContext): string {
  const dir = mkdtempSync(join(tmpdir(), 'apex-files-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  return dir;
}

test('a file is whole after a write that was cut', async (t) => {
  const dir = toy(t);
  const [file, script, cut] = [join(dir, 'state.json'), join(dir, 'write.mjs'), join(dir, 'cut.mjs')];
  writeFileSync(file, '{"old": true}');
  // every write through node:fs/promises stops once the file is open and empty, and takes the process with it.
  // Control, with the file written in place: file after a cut write: Unexpected end of JSON input
  writeFileSync(
    cut,
    `import fs from 'node:fs';
import { syncBuiltinESMExports } from 'node:module';
const whole = fs.promises.writeFile;
fs.promises.writeFile = async (path, data, options) => {
  await whole(path, '', options);
  // an exit and not a signal: run() throws on a signalled program, and Windows alone reports one as an exit code
  process.exit(9);
};
syncBuiltinESMExports();
`,
  );
  writeFileSync(script, `import { writeWhole } from ${FILES};\nawait writeWhole(process.argv[2], JSON.stringify({ new: 'x'.repeat(100) }));\n`);
  const ran = await run(process.execPath, ['--import', pathToFileURL(cut).href, script, file]);
  assert.equal(ran.code, 9, ran.stderr);
  try {
    assert.deepEqual(JSON.parse(readFileSync(file, 'utf8')), { old: true });
  } catch (error) {
    assert.fail(`file after a cut write: ${(error as Error).message}`);
  }
});

test('row 46: a file is written with the line ends it was given, on every system, and nothing is left beside it', async (t) => {
  const dir = toy(t);
  const file = join(dir, 'a');
  await writeWhole(file, 'one\ntwo\n');
  await writeWhole(file, 'ñ\nthree\n');
  assert.deepEqual(readFileSync(file), Buffer.from('ñ\nthree\n'));
  assert.equal(await readText(file), 'ñ\nthree\n');
  assert.deepEqual(readdirSync(dir), ['a']);
  await assert.rejects(readText(join(dir, 'none')), { code: 'ENOENT' });
});

test('row 45: a refused replace or read is tried eight times in all, any other error once', async () => {
  const cases: [code: string, fails: number, calls: number, ok: boolean][] = [
    ['EPERM', 7, 8, true],
    ['EACCES', 1, 2, true],
    ['EBUSY', 1, 2, true],
    ['EPERM', 8, 8, false],
    ['ENOENT', 1, 1, false],
  ];
  for (const [code, fails, calls, ok] of cases) {
    let made = 0;
    const pauses: number[] = [];
    const answer = retried(
      async () => {
        if (++made <= fails) throw Object.assign(new Error(code), { code });
        return 'done';
      },
      async (ms) => void pauses.push(ms),
    );
    if (ok) assert.equal(await answer, 'done');
    else await assert.rejects(answer, { code });
    assert.equal(made, calls, `${code} ${fails}`);
    assert.deepEqual(pauses, [50, 100, 200, 400, 800, 1600, 3200].slice(0, calls - 1));
  }
});

// Control, with the line and its LF added in two writes: 199 !== 800
test('lines added by several programs at once are each whole', async (t) => {
  const dir = toy(t);
  const [file, script] = [join(dir, 'log'), join(dir, 'add.mjs')];
  writeFileSync(
    script,
    `import { appendLine } from ${FILES};
for (let n = 0; n < 200; n++) await appendLine(process.argv[2], process.argv[3].repeat(2000));
`,
  );
  const all = await Promise.all(['a', 'b', 'c', 'd'].map((letter) => run(process.execPath, [script, file, letter])));
  assert.deepEqual(all.map((one) => one.code), [0, 0, 0, 0], all.map((one) => one.stderr).join(''));
  const lines = readFileSync(file, 'utf8').split('\n').slice(0, -1);
  assert.equal(lines.filter((line) => /^(a{2000}|b{2000}|c{2000}|d{2000})$/.test(line)).length, 800);
  assert.equal(lines.length, 800);
  await assert.rejects(appendLine(file, 'two\nlines'), /line/);
});

/** Runs a Windows tool from System32: Git's folders on PATH hold another whoami. */
async function system32(name: string, args: string[]): Promise<string> {
  const ran = await run(join(process.env.SystemRoot!, 'System32', name), args);
  assert.equal(ran.code, 0, ran.stdout + ran.stderr);
  return ran.stdout;
}

// Control, with Node's mode 0600 alone on Windows: entries of the private file = 3, want 1
test('a private file can be read by its user alone', async (t) => {
  const dir = toy(t);
  const file = join(dir, 'secret');
  if (WINDOWS) {
    // three entries for the folder on every machine: the user, the system and the administrators, all inherited by a plain file
    const user = (await system32('whoami.exe', ['/user', '/fo', 'csv', '/nh'])).match(/S-1-[0-9-]+/)![0];
    const grants = [user, 'S-1-5-18', 'S-1-5-32-544'].map((sid) => `*${sid}:(OI)(CI)F`);
    await system32('icacls.exe', [dir, '/inheritance:r', '/grant:r', ...grants]);
  } else {
    writeFileSync(file, 'old', { mode: 0o666 });
  }
  await writePrivate(file, 'key\n');
  assert.equal(readFileSync(file, 'utf8'), 'key\n');
  assert.deepEqual(readdirSync(dir), ['secret']);
  if (WINDOWS) {
    const entries = (await system32('icacls.exe', [file])).split('\n').filter((line) => line.includes(':('));
    assert.equal(entries.length, 1, `entries of the private file = ${entries.length}, want 1`);
    const me = (await system32('whoami.exe', [])).trim().toLowerCase();
    assert.ok(entries[0]!.toLowerCase().includes(`${me}:(`), entries[0]);
  } else {
    assert.equal(statSync(file).mode & 0o777, 0o600);
  }
});
