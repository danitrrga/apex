// The runner of the planted faults, on a toy project: what it says of a fault its test catches, of one no test catches, and of
// one that cannot be planted or judged.
//
// The source file of the toy has types, as src/ does.
//
// Control, with a plant that no longer fits passed over: fault with no place in the code = passed, want an error
// Seen red with a `.ts` file checked by `node --check`: ERROR caught: with the plant, app.ts cannot be read
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { main } from '../faults/run.ts';

const APP = 'export const add = (a: number, b: number): number => a + b;\nexport const sub = (a: number, b: number): number => a - b;\n';

interface Plant {
  file: string;
  text: string;
  new: string;
  tests: string[];
}

interface Saved {
  sides: { python: { faults: Record<string, { caught_by: { test: string; saw: string }[] }> } };
  check_minutes?: number[];
}

/** A project with one source file, its test files and the given plants; `calls` gets a line for each test run. */
function toy(plants: Record<string, Plant>, tests: Record<string, string> = {}) {
  const home = mkdtempSync(join(tmpdir(), 'apex-faults-toy-'));
  const root = join(home, 'project');
  const calls = join(home, 'calls');
  const put = (path: string, text: string) => {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  };
  const check = `import { appendFileSync } from 'node:fs';
import { add } from '../app.ts';
appendFileSync(${JSON.stringify(calls)}, 'run\\n');
if (add(2, 3) !== 5) { console.log('FAIL: add(2, 3) is not 5'); process.exit(1); }
`;
  put('app.ts', APP);
  for (const [name, text] of Object.entries({ 'check.mjs': check, ...tests })) put(`tests/${name}`, text);
  put('src/faults/faults.json', JSON.stringify({ faults: Object.keys(plants).map((id) => ({ id, group: 'gate', what: id })) }));
  put('src/faults/plants-python.json', JSON.stringify(plants));
  // a test file that is red without a fault, and counted too
  put('tests/red.mjs', `import { appendFileSync } from 'node:fs';
appendFileSync(${JSON.stringify(calls)}, 'run\\n');
process.exit(1);
`);
  const run = async (...args: string[]) => {
    const said: string[] = [];
    const code = await main(['--side', 'python', '--root', root, ...args], (line) => said.push(line));
    return { code, said: said.join('\n') };
  };
  return {
    root,
    put,
    run,
    saved: () => JSON.parse(readFileSync(join(root, 'src/faults/baseline.json'), 'utf8')) as Saved,
    calls: () => readFileSync(calls, 'utf8').split('\n').filter(Boolean).length,
    remove: () => rmSync(home, { recursive: true, force: true }),
  };
}

const plant = (text: string, next: string, tests = ['tests/check.mjs']): Plant => ({ file: 'app.ts', text, new: next, tests });
const CAUGHT = plant('a + b', 'a * b');
const MISSED = plant('a - b', 'a + b');

test('a fault that is caught, one that is not, and one whose place in the code is gone', async () => {
  const t = toy({ caught: CAUGHT, missed: MISSED, gone: plant('a / b', 'a + b') });
  try {
    const { code, said } = await t.run();
    const faults = t.saved().sides.python.faults;
    assert.equal(faults.gone, undefined, 'fault with no place in the code = passed, want an error');
    assert.equal(code, 1, `fault with no place in the code = passed, want an error\n${said}`);
    assert.match(said, /ERROR gone: .*app\.ts/);
    assert.deepEqual(faults.caught?.caught_by, [{ test: 'tests/check.mjs', saw: 'FAIL: add(2, 3) is not 5' }]);
    assert.deepEqual(faults.missed?.caught_by, [], said);
    assert.match(said, /caught .*tests\/check\.mjs/);
    assert.match(said, /NOT CAUGHT missed/);
    assert.equal(readFileSync(join(t.root, 'app.ts'), 'utf8'), APP, 'the fault was planted in the project itself');
  } finally {
    t.remove();
  }
});

test('a run goes on where it was, and starts again when the tree has changed', async () => {
  const t = toy({ caught: CAUGHT, missed: MISSED });
  try {
    t.put('src/faults/baseline.json', JSON.stringify({ check_minutes: [1, 2] }));
    assert.equal((await t.run('--only', 'caught')).code, 0);
    assert.equal(t.calls(), 2, 'one run on the clean tree, one with the fault');
    assert.equal((await t.run()).code, 0);
    assert.equal(t.calls(), 3, 'only the fault that had no result');
    assert.equal((await t.run()).code, 0);
    assert.equal(t.calls(), 3, 'nothing is left to run');
    t.put('other.txt', 'the tree is another one now\n');
    assert.equal((await t.run()).code, 0);
    assert.equal(t.calls(), 6);
    assert.deepEqual(t.saved().check_minutes, [1, 2]);
  } finally {
    t.remove();
  }
});

// Seen red with only a green result remembered: 5 !== 4
test('a test file that is red without a fault is tried once, not for every fault', async () => {
  const tests = ['tests/check.mjs', 'tests/red.mjs'];
  const t = toy({ caught: plant('a + b', 'a * b', tests), missed: plant('a - b', 'a + b', tests) });
  try {
    assert.equal((await t.run()).code, 0);
    assert.equal(t.calls(), 4, 'each test file once without a fault, then the green one with each fault');
  } finally {
    t.remove();
  }
});

// Each is a fault that would count as caught, or as missed, without anything having judged it.
const UNJUDGED: [label: string, plants: Record<string, Plant>, tests: Record<string, string>][] = [
  ['a plant that breaks the syntax', { x: plant('a + b', 'a +') }, {}],
  ['a place that is there twice', { x: plant('export const', 'const') }, {}],
  ['a test that is red without a fault', { x: plant('a + b', 'a * b', ['tests/red.mjs']) }, {}],
  ['a test that did not run', { x: plant('a + b', 'a * b', ['tests/skip.mjs']) }, { 'skip.mjs': 'process.exit(77);\n' }],
  ['a test that is not there', { x: plant('a + b', 'a * b', ['tests/none.mjs']) }, {}],
  ['no fault at all', {}, {}],
];

test('what was not judged is an error, never a result', async () => {
  for (const [label, plants, tests] of UNJUDGED) {
    const t = toy(plants, tests);
    try {
      const { code, said } = await t.run();
      assert.equal(code, 1, `${label} = passed, want an error\n${said}`);
      if (plants.x) assert.equal(t.saved().sides.python.faults.x, undefined, `${label} has a result`);
    } finally {
      t.remove();
    }
  }
});

test('a fault without a plant, or a plant without a fault, is an error', async () => {
  for (const faults of [['caught', 'bare'], []]) {
    const t = toy({ caught: CAUGHT });
    try {
      t.put('src/faults/faults.json', JSON.stringify({ faults: faults.map((id) => ({ id, group: 'gate', what: id })) }));
      assert.equal((await t.run()).code, 1, `faults ${faults.join()} against the plant "caught" = passed, want an error`);
    } finally {
      t.remove();
    }
  }
});

// Control, with the line kept as printed: saw = a path of a person's home folder, want ~
test('what is written down holds no path of the home folder', async () => {
  // put together here: a written-out home path is what this repository refuses to hold
  const printed = `FAIL: kept ${['C:', 'Users', 'someone', 'x'].join('\\')} and ${['', 'home', 'someone', 'y'].join('/')}`;
  const say = `console.log(${JSON.stringify(printed)}); process.exit(1);`;
  const loud = `import { add } from '../app.ts';\nif (add(2, 3) !== 5) { ${say} }\n`;
  const t = toy({ x: plant('a + b', 'a * b', ['tests/loud.mjs']) }, { 'loud.mjs': loud });
  try {
    assert.equal((await t.run()).code, 0);
    const [caught] = t.saved().sides.python.faults.x?.caught_by ?? [];
    assert.equal(caught?.saw, String.raw`FAIL: kept ~\x and ~/y`, "saw = a path of a person's home folder, want ~");
  } finally {
    t.remove();
  }
});
