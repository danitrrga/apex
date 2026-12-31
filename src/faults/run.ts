// `node src/faults/run.ts --side python|ts [--only id,id] [--root DIR]` puts one fault of faults.json into a copy of the tree, as
// plants-<side>.json says, runs the test files named there and writes to baseline.json which of them turned red. Each result is
// written at once, and a run that was cut goes on with what has none for the same tree. It takes an hour or more: run it alone.
//
// Exit 1: a plant whose place is gone or breaks the syntax, a fault no test file could judge, or no fault tried. A fault that no
// test catches is a result and not an error.
import { createHash } from 'node:crypto';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { basename, join, relative, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { writeWhole } from '../system/files.ts';
import { findProgram, run, type Output } from '../system/programs.ts';

interface Plant {
  file: string;
  text: string;
  new: string;
  tests: string[];
}

interface Result {
  group: string;
  caught_by: { test: string; saw: string }[];
  stayed_green: string[];
  could_not_judge: string[];
}

interface Side {
  tree: string;
  /** exit code of each test file on the tree without a fault; only 0 lets a file judge */
  clean: Record<string, number>;
  faults: Record<string, Result>;
}

interface Baseline {
  test_lines?: Record<string, number>;
  check_minutes?: unknown;
  sides?: Record<string, Side>;
}

const SKIPPED = new Set(['.git', '.apex', '.apex-agent', '.claude', 'node_modules', '__pycache__']);
const TEST_LIMIT_MS = 20 * 60_000;

function read<T>(path: string): T {
  return JSON.parse(readFileSync(path, 'utf8')) as T;
}

/** The files of the tree as a run sees them, without the results it writes itself. */
function treeFiles(root: string): string[] {
  const found: string[] = [];
  const walk = (folder: string) => {
    for (const entry of readdirSync(join(root, folder), { withFileTypes: true })) {
      const path = folder ? `${folder}/${entry.name}` : entry.name;
      if (SKIPPED.has(entry.name) || path === 'src/faults/baseline.json') continue;
      if (entry.isDirectory()) walk(path);
      else if (entry.isFile()) found.push(path);
    }
  };
  walk('');
  return found.sort();
}

function fingerprint(root: string): string {
  const hash = createHash('sha256');
  for (const path of treeFiles(root)) hash.update(`${path}\0`).update(readFileSync(join(root, path))).update('\0');
  return hash.digest('hex').slice(0, 16);
}

function testLines(root: string): Record<string, number> {
  const count = (pattern: RegExp) => treeFiles(root)
    .filter((path) => pattern.test(path))
    .reduce((sum, path) => sum + readFileSync(join(root, path), 'utf8').split('\n').length - 1, 0);
  return { python: count(/^tests\/.*\.py$/), typescript: count(/^src\/test\/.*\.ts$/) };
}

function environment(temporary: string): NodeJS.ProcessEnv {
  const kept = Object.entries(process.env).filter(([name]) => !/^(GIT_|NODE_TEST_CONTEXT$|NODE_OPTIONS$)/.test(name));
  const git = { GIT_CONFIG_GLOBAL: process.platform === 'win32' ? 'NUL' : '/dev/null', GIT_CONFIG_NOSYSTEM: '1' };
  return { ...Object.fromEntries(kept), ...git, TMPDIR: temporary, TEMP: temporary, TMP: temporary };
}

interface Copy {
  tree: string;
  env: NodeJS.ProcessEnv;
  remove: () => void;
}

/** The tree as a repository of its own, since some tests ask git about it, beside an empty folder for what they leave. */
async function copyTree(root: string): Promise<Copy> {
  const folder = mkdtempSync(join(tmpdir(), 'apex-fault-'));
  const tree = join(folder, 'tree');
  const temporary = join(folder, 'tmp');
  mkdirSync(temporary);
  for (const path of treeFiles(root)) cpSync(join(root, path), join(tree, path));
  const env = environment(temporary);
  const who = ['-c', 'user.name=faults', '-c', 'user.email=faults'];
  for (const args of [['init', '-q'], ['add', '-A'], [...who, 'commit', '-q', '--no-verify', '-m', 'the tree']]) {
    const done = await run('git', args, { cwd: tree, env });
    if (done.code !== 0) throw new Error(`git ${args.join(' ')}: ${done.stderr}`);
  }
  const remove = () => {
    try {
      rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch (error) {
      // a program a test left behind still holds a file; the results do not depend on it
      console.error(`left behind: ${folder}: ${(error as Error).message}`);
    }
  };
  return { tree, env, remove };
}

function python(): string {
  const names = process.platform === 'win32' ? ['python', 'python3'] : ['python3', 'python'];
  const found = names.find((name) => findProgram(name));
  if (!found) throw new Error('no python on PATH');
  return found;
}

function runTest(copy: Copy, test: string): Promise<Output> {
  const options = { cwd: copy.tree, env: copy.env, timeoutMs: TEST_LIMIT_MS };
  if (test.endsWith('.py')) return run(python(), [test], options);
  // src/test/run.ts counts what ran: Node itself passes a file without a test
  if (test.endsWith('.test.ts')) return run(process.execPath, ['src/test/run.ts', basename(test, '.test.ts')], options);
  return run(process.execPath, [test], options);
}

// a name in a home folder is personal, and the results are committed; a test prints its paths with one or two backslashes
const HOME = /(?:[A-Za-z]:|\/[A-Za-z](?=[\\/]))?[\\/]+(?:Users|home)[\\/]+[^\\/'"\s]+/g;

/** The line that shows why a test was red. */
function saw({ stdout, stderr }: Output): string {
  const lines = `${stdout}\n${stderr}`.split('\n').map((line) => line.trim()).filter(Boolean);
  return (lines.find((line) => /^(FAIL|[\w.]*(Error|Exception):)/.test(line)) ?? lines.at(-1) ?? '').replace(HOME, '~').slice(0, 300);
}

/** Puts the fault into the copy. A plant that does not fit, or leaves a file nothing can read, would judge nothing. */
async function plantInto(copy: Copy, { file, text, new: next }: Plant): Promise<void> {
  const path = join(copy.tree, file);
  if (relative(copy.tree, resolve(path)).startsWith('..')) throw new Error(`${file} is outside the tree`);
  if (!existsSync(path)) throw new Error(`no file ${file}`);
  const source = readFileSync(path, 'utf8').replaceAll('\r\n', '\n');
  const places = source.split(text).length - 1;
  if (places !== 1) throw new Error(`${file} holds the text to replace ${places} times, want once`);
  const planted = source.replace(text, () => next);
  writeFileSync(path, planted);
  const unreadable = (why: string) => new Error(`with the plant, ${file} cannot be read: ${why}`);
  // `node --check` does not strip types, so it reads no TypeScript
  if (file.endsWith('.ts')) {
    try {
      stripTypeScriptTypes(planted);
    } catch (error) {
      throw unreadable((error as Error).message.split('\n')[0]!);
    }
    return;
  }
  const check = file.endsWith('.py')
    ? await run(python(), ['-c', 'import sys; compile(open(sys.argv[1], "rb").read(), sys.argv[1], "exec")', file], { cwd: copy.tree })
    : /\.(mjs|js)$/.test(file) ? await run(process.execPath, ['--check', file], { cwd: copy.tree }) : undefined;
  if (check && check.code !== 0) throw unreadable(saw(check));
}

export async function main(argv: string[], print: (line: string) => void = console.log): Promise<number> {
  const { values } = parseArgs({
    args: argv,
    options: { side: { type: 'string' }, only: { type: 'string' }, root: { type: 'string' } },
  });
  const { side } = values;
  if (side !== 'python' && side !== 'ts') {
    print('usage: node src/faults/run.ts --side python|ts [--only id,id] [--root DIR]');
    return 1;
  }
  const root = resolve(values.root ?? join(import.meta.dirname, '..', '..'));
  const folder = join(root, 'src', 'faults');
  const plantsFile = join(folder, `plants-${side}.json`);
  if (!existsSync(plantsFile)) {
    print(`ERROR: no plants for the side ${side}: ${plantsFile}; no fault tried`);
    return 1;
  }
  const { faults } = read<{ faults: { id: string; group: string; what: string }[] }>(join(folder, 'faults.json'));
  const plants = read<Record<string, Plant>>(plantsFile);
  const only = values.only?.split(',');
  const unknown = [...Object.keys(plants), ...(only ?? [])].filter((id) => !faults.some((fault) => fault.id === id));
  let errors = 0;
  const error = (line: string) => {
    errors++;
    print(`ERROR ${line}`);
  };
  for (const id of unknown) error(`${id}: faults.json names no such fault`);

  const baselineFile = join(folder, 'baseline.json');
  const baseline: Baseline = existsSync(baselineFile) ? read(baselineFile) : {};
  const tree = fingerprint(root);
  const old = baseline.sides?.[side];
  const state: Side = old?.tree === tree ? old : { tree, clean: {}, faults: {} };
  baseline.test_lines = testLines(root);
  baseline.sides = { ...baseline.sides, [side]: state };
  const save = () => writeWhole(baselineFile, `${JSON.stringify(baseline, null, 2)}\n`);
  await save();

  /** The test files of `tests` that are green without a fault: only those can tell that a fault is there. */
  const judging = async (tests: string[]): Promise<string[]> => {
    const unrun = tests.filter((test) => state.clean[test] !== 0);
    if (unrun.length) {
      const copy = await copyTree(root);
      try {
        for (const test of unrun) {
          if (!existsSync(join(copy.tree, test))) continue;
          const done = await runTest(copy, test);
          state.clean[test] = done.code;
          if (done.code !== 0) print(`cannot judge: ${test} ended with ${done.code} without a fault: ${saw(done)}`);
          await save();
        }
      } finally {
        copy.remove();
      }
    }
    return tests.filter((test) => state.clean[test] === 0);
  };

  const attempt = async (id: string, group: string): Promise<Result> => {
    const plant = plants[id];
    if (!plant) throw new Error(`plants-${side}.json has no plant for it`);
    const tests = await judging(plant.tests);
    const result: Result = { group, caught_by: [], stayed_green: [], could_not_judge: plant.tests.filter((t) => !tests.includes(t)) };
    const copy = await copyTree(root);
    try {
      await plantInto(copy, plant);
      for (const test of tests) {
        const done = await runTest(copy, test);
        if (done.code === 0) result.stayed_green.push(test);
        else if (done.code === 77) result.could_not_judge.push(test);
        else result.caught_by.push({ test, saw: saw(done) });
      }
    } finally {
      copy.remove();
    }
    if (!result.caught_by.length && !result.stayed_green.length) {
      throw new Error(`no test file could judge it: ${result.could_not_judge.join(', ') || 'none is named'}`);
    }
    return result;
  };

  let tried = 0;
  for (const { id, group } of faults) {
    if (only && !only.includes(id)) continue;
    try {
      const result = state.faults[id] ?? (await attempt(id, group));
      state.faults[id] = result;
      await save();
      tried++;
      const by = result.caught_by.map((caught) => caught.test).join(', ');
      print(by ? `caught ${id}: ${by}` : `NOT CAUGHT ${id}: green: ${result.stayed_green.join(', ')}`);
    } catch (failure) {
      error(`${id}: ${(failure as Error).message}`);
    }
  }
  const caught = Object.values(state.faults).filter((result) => result.caught_by.length).length;
  print(`${tried} fault(s) tried, ${errors} error(s); ${side}: ${caught} of ${Object.keys(state.faults).length} with a result are caught`);
  return errors || !tried ? 1 : 0;
}

if (import.meta.main) process.exitCode = await main(process.argv.slice(2));
