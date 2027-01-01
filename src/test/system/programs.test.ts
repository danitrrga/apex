// Rows 40 and 49 of the map, and trial 4 of the plan.
//
// Controls, each with one rule of programs.ts broken: every PATH entry taken: + 'apexprobe.exe' - undefined; .cmd taken: a;
// latin1 output: + 'Ã± ÿ ok'; no maxBuffer: ERR_CHILD_PROCESS_STDIO_MAXBUFFER
import assert from 'node:assert/strict';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { startApart } from '../../system/processes.ts';
import { findProgram, findPython, run } from '../../system/programs.ts';

const WINDOWS = process.platform === 'win32';
const EXE = WINDOWS ? '.exe' : '';

function toy(t: TestContext): string {
  const dir = mkdtempSync(join(tmpdir(), 'apex-programs-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  return dir;
}

/** A real program in `dir`, under a name no machine has. */
function plant(dir: string): void {
  const file = join(dir, `apexprobe${EXE}`);
  copyFileSync(process.execPath, file);
  chmodSync(file, 0o755);
}

test('row 40: a program in the working folder is never started', async (t) => {
  const [cwd, path] = [process.cwd(), process.env.PATH];
  // before toy(), so that the folder is left before it is removed
  t.after(() => {
    process.chdir(cwd);
    process.env.PATH = path;
  });
  const dir = toy(t);
  plant(dir);
  process.chdir(dir);
  process.env.PATH = ['', '.', `.${WINDOWS ? '\\' : '/'}`, path].join(delimiter);
  assert.equal(findProgram('apexprobe'), undefined);
  await assert.rejects(run('apexprobe', ['-v']), /not found/);
  await assert.rejects(run(`./apexprobe${EXE}`, ['-v']), /not found/);
  // the same file is found once its folder is named in full, so the refusals above are about the folder
  process.env.PATH = dir;
  assert.equal(findProgram('apexprobe'), join(dir, `apexprobe${EXE}`));
  assert.equal((await run('apexprobe', ['-v'])).stdout.trim(), process.version);
});

test('row 40: only a real program is found: .exe and .com on Windows, an executable file elsewhere', (t) => {
  const dir = toy(t);
  for (const name of ['a.cmd', 'b.bat', 'c']) writeFileSync(join(dir, name), 'x', { mode: 0o644 });
  mkdirSync(join(dir, `d${EXE}`));
  for (const name of ['a', 'b', 'c', 'd', 'a.cmd']) assert.equal(findProgram(name, dir), undefined, name);
  if (WINDOWS) {
    writeFileSync(join(dir, 'e.com'), 'x');
    assert.equal(findProgram('e', `"${dir}"`), join(dir, 'e.com'));
    assert.equal(findProgram('e', dir.slice(2)), undefined, 'a folder without a drive');
  }
});

/** This environment with `path` as its one PATH, under the name `key`. */
function withPath(path: string, key = WINDOWS ? 'Path' : 'PATH'): NodeJS.ProcessEnv {
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => name.toUpperCase() !== 'PATH'));
  return { ...env, [key]: path };
}

// Seen red: Missing expected rejection: the caller took the program away
test('row 40: a program is looked for on the PATH the caller gives, not on the one of this process', async (t) => {
  const path = process.env.PATH;
  t.after(() => {
    process.env.PATH = path;
  });
  const [here, there] = [toy(t), toy(t)];
  plant(here);
  process.env.PATH = here;
  await assert.rejects(run('apexprobe', ['-v'], { env: withPath('') }), /not found/, 'the caller took the program away');
  await assert.rejects(startApart('apexprobe', ['-v'], { env: withPath('') }), /not found/);
  await assert.rejects(run('apexprobe', ['-v'], { env: {} }), /not found/, 'an environment without a PATH');
  process.env.PATH = there;
  for (const key of WINDOWS ? ['Path', 'PATH', 'pAtH'] : ['PATH']) {
    const out = await run('apexprobe', ['-v'], { env: withPath(here, key) });
    assert.equal(out.stdout.trim(), process.version, key);
  }
  assert.ok((await startApart('apexprobe', ['-v'], { env: withPath(here) })) > 0);
});

// Seen red on Windows: Missing expected rejection. Elsewhere such a path is no path, and is not found either way.
test('row 40: a path that is not whole is not taken as a full path', async (t) => {
  const dir = toy(t);
  plant(dir);
  // on Windows: the same file without its drive, which would be read on whatever drive is current
  const partial = WINDOWS ? join(dir, `apexprobe${EXE}`).slice(2) : `apexprobe${EXE}/.`;
  await assert.rejects(run(partial, ['-v']), /not found/);
});

// Seen red: the requested module does not provide an export named 'findPython'
test('the Python taken is the first that answers: `python` first on Windows, `python3` first elsewhere', async (t) => {
  const dir = toy(t);
  const [first, second] = (WINDOWS ? ['python', 'python3'] : ['python3', 'python']).map((name) => join(dir, name + EXE)) as [string, string];
  // a stand-in that answers: a copy of Node, which reads `-c <file>` as "check this file", and a shell script elsewhere
  const good = join(dir, 'good.js');
  writeFileSync(good, '');
  const answers = (file: string) => {
    if (WINDOWS) copyFileSync(process.execPath, file);
    else writeFileSync(file, '#!/bin/sh\nexit 0\n', { mode: 0o755 });
  };
  const fails = (file: string) => writeFileSync(file, WINDOWS ? 'no program' : '#!/bin/sh\nexit 9\n', { mode: 0o755 });
  assert.equal(await findPython(good, dir), undefined, 'none there');
  fails(first);
  assert.equal(await findPython(good, dir), undefined, 'one that does not answer');
  answers(second);
  assert.equal(await findPython(good, dir), second);
  answers(first);
  assert.equal(await findPython(good, dir), first);
});

test('a run gives the exit code and both outputs, and hands over its input', async () => {
  const script = 'process.stdin.pipe(process.stdout); process.stderr.write("e"); process.exitCode = 3';
  assert.deepEqual(await run(process.execPath, ['-e', script], { input: 'in' }), { code: 3, stdout: 'in', stderr: 'e' });
});

test('row 49: output is read as UTF-8, and a byte that is none does not lose the rest', async () => {
  const script = 'process.stdout.write(Buffer.from([0xc3, 0xb1, 0x20, 0xff, 0x20, 0x6f, 0x6b]))';
  assert.equal((await run(process.execPath, ['-e', script])).stdout, 'ñ \ufffd ok');
});

test('a large answer comes back whole', async () => {
  const out = await run(process.execPath, ['-e', 'process.stdout.write("x".repeat(3 * 1024 * 1024))']);
  assert.equal(out.stdout.length, 3 * 1024 * 1024);
});

test('a program past its time limit is ended and is an error', async () => {
  await assert.rejects(run(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], { timeoutMs: 200 }), /did not end within/);
});

// Seen red: node did not end within Infinity ms
test('a time limit that is not finite, or longer than a timer of Node, does not cut the run', async () => {
  for (const timeoutMs of [Infinity, 2 ** 32]) {
    assert.equal((await run(process.execPath, ['-e', ''], { timeoutMs })).code, 0, String(timeoutMs));
  }
});

test('trial 4: .ts runs from a folder behind a link, and a move of the link leaves a running program alone', async (t) => {
  const dir = toy(t);
  const go = join(dir, 'go');
  const link = join(dir, 'current');
  for (const version of ['v1', 'v2']) {
    mkdirSync(join(dir, version));
    writeFileSync(join(dir, version, 'package.json'), '{"type": "module"}');
    writeFileSync(join(dir, version, 'later.ts'), `export const version: string = '${version}';\n`);
    writeFileSync(
      join(dir, version, 'main.ts'),
      `import { existsSync, writeFileSync } from 'node:fs';
const go: string = process.argv[2]!;
writeFileSync(go + '.ready', '');
while (!existsSync(go)) await new Promise((r) => setTimeout(r, 10));
console.log((await import('./later.ts')).version);
`,
    );
  }
  const point = (version: string) => symlinkSync(join(dir, version), link, 'junction');
  point('v1');
  const running = run(process.execPath, [join(link, 'main.ts'), go], { timeoutMs: 20_000 });
  while (!existsSync(`${go}.ready`)) await pause(10);
  unlinkSync(link);
  point('v2');
  writeFileSync(go, '');
  const old = await running;
  const next = await run(process.execPath, [join(link, 'main.ts'), go]);
  writeFileSync(join(dir, 'v1', 'enum.ts'), 'enum A { B }\nconsole.log(A.B);\n');
  const refused = await run(process.execPath, [join(dir, 'v1', 'enum.ts')]);
  console.log(`trial 4 on ${process.platform}: running=${old.stdout.trim()} next=${next.stdout.trim()} enum exit=${refused.code}`);
  assert.deepEqual([old.stdout.trim(), next.stdout.trim()], ['v1', 'v2'], old.stderr + next.stderr);
  assert.notEqual(refused.code, 0);
  assert.match(refused.stderr, /enum/);
});
