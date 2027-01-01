// The one way the tests of src/ are started. `node --test` counts an empty folder and a file without a test as passed, so this
// counts what ran in each file. `node test/run.ts [name...]` runs the tests whose file or folder has that name, or all of them.
import { spawnSync } from 'node:child_process';
import { readdirSync } from 'node:fs';
import { join, relative, resolve, sep } from 'node:path';
import type { TestEvent } from 'node:test/reporters';

const ROOT = import.meta.dirname;

interface Line {
  file: string;
  name: string;
  failed?: string;
  skipped?: string;
  suite?: boolean;
  fileEntry?: boolean;
  output?: string;
}

/** Node loads this file a second time, as the reporter of the run it started. */
export default async function* report(events: AsyncIterable<TestEvent>): AsyncGenerator<string> {
  for await (const event of events) {
    let line: Line | undefined;
    if (event.type === 'test:pass' || event.type === 'test:fail') {
      const { file = '', name, nesting, skip, todo, details } = event.data;
      const skipped = skip ?? todo;
      line = { file, name, suite: details.type === 'suite', fileEntry: nesting === 0 && resolve(ROOT, name) === file };
      if (skipped !== undefined && skipped !== false) line.skipped = String(skipped);
      else if (event.type === 'test:fail') {
        const error = event.data.details.error;
        const cause = error.cause;
        line.failed = cause instanceof Error ? (cause.stack ?? cause.message) : String(cause ?? error.message);
      }
    } else if (event.type === 'test:stdout' || event.type === 'test:stderr') {
      line = { file: event.data.file, name: '', output: event.data.message };
    }
    if (line) yield JSON.stringify(line) + '\n';
  }
}

function testFiles(names: string[]): { files: string[]; unknown: string[] } {
  const all = readdirSync(ROOT, { recursive: true, encoding: 'utf8' })
    .filter((path) => path.endsWith('.test.ts'))
    .sort();
  const has = (path: string, name: string) => path.replace(/\.test\.ts$/, '').split(sep).includes(name);
  return {
    files: names.length ? all.filter((path) => names.some((name) => has(path, name))) : all,
    unknown: names.filter((name) => !all.some((path) => has(path, name))),
  };
}

function main(names: string[]): number {
  const { files, unknown } = testFiles(names);
  if (unknown.length || !files.length) {
    console.log(unknown.length ? `FAIL: no test is named ${unknown.join(', ')}` : `FAIL: no test file under ${ROOT}`);
    return 1;
  }
  // a test that hangs is red under its name in place of taking the job with it; the exit is forced, since what it left open
  // would keep its process alive. A loop that never yields is not reached: the caller's own limit is for that
  const limit = process.env.APEX_TS_TIMEOUT_MS || '300000';
  const run = spawnSync(
    process.execPath,
    ['--test', `--test-timeout=${limit}`, '--test-force-exit', `--test-reporter=${import.meta.url}`, '--test-reporter-destination=stdout', ...files],
    { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], maxBuffer: 256 * 1024 * 1024 },
  );
  const found = new Map(files.map((path) => [join(ROOT, path), 0]));
  let ran = 0;
  let failed = 0;
  let gaps = 0;
  const shown = (file: string) => relative(resolve(ROOT, '..'), file).replaceAll(sep, '/');
  for (const text of (run.stdout ?? '').split('\n').filter(Boolean)) {
    const line = JSON.parse(text) as Line;
    if (line.output !== undefined) {
      process.stdout.write(line.output);
      continue;
    }
    if (line.failed !== undefined) {
      failed++;
      console.log(`FAIL: ${shown(line.file)}: ${line.name}: ${line.failed}`);
    }
    if (line.skipped !== undefined) {
      gaps++;
      console.log(`NOT RUN, NOT ARMED: ${shown(line.file)}: ${line.name}: ${line.skipped}`);
    }
    // a suite holds no check of its own, and Node reports a file without a test as one that passed, named after the file
    if ((line.suite && line.skipped === undefined) || line.fileEntry) continue;
    found.set(line.file, (found.get(line.file) ?? 0) + 1);
    if (line.skipped === undefined) ran++;
  }
  const empty = [...found].filter(([, tests]) => !tests).map(([file]) => shown(file));
  for (const file of empty) console.log(`FAIL: ${file}: holds no test`);
  console.log(`ran ${ran} TypeScript test(s) in ${files.length} file(s), ${failed} failed, ${gaps} not run`);
  // APEX_TS_PROOF: the CI job installs all a test may need, so a test passed over there is a failure
  const red = run.status !== 0 || failed || empty.length || !ran || (gaps && process.env.APEX_TS_PROOF);
  return red ? 1 : 0;
}

if (import.meta.main) process.exitCode = main(process.argv.slice(2));
