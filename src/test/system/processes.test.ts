// Row 43 of the map, and starting a process apart from its parent.
//
// Control, with every error of signal 0 read as dead: row 43: false !== true
// Control, with the step started by `run`: output after its parent was killed = nothing, want its last line
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { setTimeout as pause } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { isAlive, isZombie, startApart, startWithFiles } from '../../system/processes.ts';
import { findPython, run } from '../../system/programs.ts';

async function until(what: string, is: () => boolean): Promise<void> {
  for (let n = 0; !is(); n++) {
    assert.ok(n < 2000, `still not: ${what}`);
    await pause(10);
  }
}

function toy(t: TestContext): string {
  const dir = mkdtempSync(join(tmpdir(), 'apex-processes-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  return dir;
}

test('row 43: asking does not end a process, access denied means alive, and no pid is none', () => {
  assert.equal(isAlive(process.pid), true);
  assert.equal(isAlive(process.pid), true, 'still here after the question');
  // the system's own process, which a user may not signal
  assert.equal(isAlive(process.platform === 'win32' ? 4 : 1), true);
  for (const pid of [0, -1, 1.5, NaN, 2 ** 32 + process.pid]) assert.equal(isAlive(pid), false, String(pid));
});

test('a process started apart lives on after its parent, and is dead once ended', async (t) => {
  const dir = toy(t);
  const pidFile = join(dir, 'pid');
  const parent = join(dir, 'parent.mjs');
  writeFileSync(
    parent,
    `import { writeFileSync } from 'node:fs';
import { startApart } from ${JSON.stringify(pathToFileURL(join(import.meta.dirname, '../../system/processes.ts')).href)};
writeFileSync(${JSON.stringify(pidFile)}, String(await startApart(process.execPath, ['-e', 'setTimeout(() => {}, 30000)'])));
`,
  );
  const ran = await run(process.execPath, [parent], { timeoutMs: 20_000 });
  assert.equal(ran.code, 0, ran.stderr);
  const pid = Number(readFileSync(pidFile, 'utf8'));
  assert.equal(isAlive(pid), true, 'the child of an ended parent');
  process.kill(pid, 'SIGKILL');
  await until('dead', () => !isAlive(pid));
});

test('a program that cannot be started is an error', async (t) => {
  await assert.rejects(startApart('apex-no-such-program', []), /not found/);
  const dir = toy(t);
  await assert.rejects(startWithFiles('apex-no-such-program', [], { stdout: join(dir, 'o'), stderr: join(dir, 'e') }), /not found/);
});

test('a step started with files gives its number, then its exit code and what it wrote', async (t) => {
  const dir = toy(t);
  const files = { stdout: join(dir, 'out'), stderr: join(dir, 'err') };
  const code = "console.log(process.cwd()); process.stderr.write('wrong'); process.exitCode = 3";
  const step = await startWithFiles(process.execPath, ['-e', code], files, { cwd: dir });
  assert.ok(step.pid > 0);
  assert.equal(await step.ended, 3);
  assert.equal(realpathSync.native(readFileSync(files.stdout, 'utf8').trim()), realpathSync.native(dir));
  assert.equal(readFileSync(files.stderr, 'utf8'), 'wrong');
});

test('a step lives on when the program that started it is killed, with its output in files', async (t) => {
  const dir = toy(t);
  const [out, err, go, pidFile] = ['out', 'err', 'go', 'pid'].map((name) => join(dir, name));
  // the step writes its last line only when told to, which is after its parent is gone
  const step = `const fs = require('fs'); console.log('first line');
setInterval(() => { if (fs.existsSync(${JSON.stringify(go)})) { console.log('last line'); process.exit(0); } }, 10);
setTimeout(() => process.exit(1), 60000);`;
  const parent = join(dir, 'parent.mjs');
  writeFileSync(
    parent,
    `import { writeFileSync, renameSync } from 'node:fs';
import { startWithFiles } from ${JSON.stringify(pathToFileURL(join(import.meta.dirname, '../../system/processes.ts')).href)};
const step = await startWithFiles(process.execPath, ['-e', ${JSON.stringify(step)}], ${JSON.stringify({ stdout: out, stderr: err })});
writeFileSync(${JSON.stringify(pidFile + '.new')}, String(step.pid));
renameSync(${JSON.stringify(pidFile + '.new')}, ${JSON.stringify(pidFile)});
`,
  );
  const parentPid = await startApart(process.execPath, [parent]);
  t.after(() => isAlive(parentPid) && process.kill(parentPid, 'SIGKILL'));
  await until('the step is started', () => existsSync(pidFile!));
  const stepPid = Number(readFileSync(pidFile!, 'utf8'));
  t.after(() => isAlive(stepPid) && process.kill(stepPid, 'SIGKILL'));
  process.kill(parentPid, 'SIGKILL');
  await until('the parent is gone', () => !isAlive(parentPid));
  writeFileSync(go!, '');
  await until('the step ended', () => !isAlive(stepPid));
  const written = existsSync(out!) ? readFileSync(out!, 'utf8') : '';
  assert.ok(written.includes('last line'), `output after its parent was killed = ${written.trim() || 'nothing'}, want its last line`);
});

// The end of a process between the signal and the reading of /proc, with a toy /proc so that every system runs it.
// Seen red: the requested module does not provide an export named 'isZombie'
test('row 43: a process that /proc has no folder for is gone, unless it still takes a signal', (t) => {
  const proc = toy(t);
  mkdirSync(join(proc, 'self'));
  assert.equal(isZombie(0x7ffffffe, proc), true, 'no folder and no process: it is gone');
  // a /proc mounted with hidepid lacks another user's live process too
  assert.equal(isZombie(process.pid, proc), false);
});

test('row 43: an ended process that its parent has not reaped is not alive', async (t) => {
  const python = await findPython();
  if (!python) return t.skip('python is not installed');
  const dir = toy(t);
  const pidFile = join(dir, 'pid');
  const script = `import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, '-c', ''])
with open(sys.argv[1] + '.new', 'w') as f:
    f.write(str(child.pid))
os.replace(sys.argv[1] + '.new', sys.argv[1])
time.sleep(30)
`;
  const parent = await startApart(python, ['-c', script, pidFile]);
  t.after(() => process.kill(parent, 'SIGKILL'));
  await until('the pid is written', () => existsSync(pidFile));
  await until('the unreaped child is not alive', () => !isAlive(Number(readFileSync(pidFile, 'utf8'))));
  assert.equal(isAlive(parent), true);
});
