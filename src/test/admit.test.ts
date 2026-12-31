// What may enter the branch that is pushed, asked of the real gitleaks on a toy repository.
//
// Control, with only the last commit searched: a key that a later commit removed = merged, want refused
// Control, with the branch's own checkout searched: a key the branch's own rules allow = merged, want refused
// Control, with inline allow comments honoured: a key with an allow comment = merged, want refused
// Control, with no merge commit read: a key typed into a merge = merged, want refused
// Control, without --text: a key in a file with a NUL byte = merged, want refused
// Control, with the messages not searched: a key in a commit message = merged, want refused
// Control, with replace refs followed: a key behind a replaced commit = merged, want refused
// Control, with three parents let through: a key typed into a merge of three = merged, want refused
// Control, with a missing program taken as clean: without the search program = merged, want refused
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { admit } from '../build/admit.ts';
import { findProgram, run } from '../system/programs.ts';

// put together here, so that no search finds a key in this file
const PLANTED = ['ghp', 'aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xY2zA4'].join('_');
const LINE = `export const a = '${PLANTED}';\n`;

interface Toy {
  top: string;
  env: NodeJS.ProcessEnv;
  git(...args: string[]): Promise<string>;
  commit(files: Record<string, string>, message?: string): Promise<string>;
}

// neither the real home nor the real configuration, for git and for the search
async function toy(t: TestContext): Promise<Toy> {
  const dir = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-admit-test-')));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 10 }));
  writeFileSync(join(dir, 'gitconfig'), '');
  const own = { GIT_CONFIG_GLOBAL: join(dir, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1' };
  // apexFolder runs git in this process
  Object.assign(process.env, own);
  const env = { ...process.env, HOME: dir, USERPROFILE: dir };
  const top = join(dir, 'app');
  mkdirSync(top);
  const git = async (...args: string[]) => {
    const ran = await run('git', ['-C', top, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args], { env });
    assert.equal(ran.code, 0, ran.stderr);
    return ran.stdout.trim();
  };
  const commit = async (files: Record<string, string>, message = 'work') => {
    for (const [name, text] of Object.entries(files)) writeFileSync(join(top, name), text);
    await git('add', '-A');
    await git('commit', '-q', '--allow-empty', '-m', message);
    return git('rev-parse', 'HEAD');
  };
  await git('init', '-q', '-b', 'main');
  await commit({ 'readme': 'first\n' });
  await git('switch', '-q', '-c', 'work');
  return { top, env, git, commit };
}

const skip = !findProgram('gitleaks') && 'gitleaks is not installed';

async function refused(world: Toy, what: string) {
  const answer = await admit(world.top, 'main', 'work', world.env);
  assert.ok(!answer.admitted, `${what} = merged, want refused`);
  assert.ok(!JSON.stringify(answer).includes(PLANTED.slice(4)), 'the answer holds the value of the key');
  return answer;
}

test('a branch without a secret is admitted, with every commit of it searched', { skip }, async (t) => {
  const world = await toy(t);
  await world.commit({ 'a.ts': 'export const a = 1;\n' });
  await world.commit({ 'b.ts': 'export const b = 2;\n' });
  assert.deepEqual(await admit(world.top, 'main', 'work', world.env), { admitted: true, commits: 2 });
});

test('a key is refused with its commit, file and line, also after a later commit took it out', { skip }, async (t) => {
  const world = await toy(t);
  const planted = await world.commit({ 'a.ts': `// one\n${LINE}` });
  await world.commit({ 'a.ts': '// one\n' });
  const answer = await refused(world, 'a key that a later commit removed');
  assert.deepEqual(answer.hits.map(({ commit, file, line }) => ({ commit, file, line })), [{ commit: planted, file: 'a.ts', line: 2 }]);
  assert.match(answer.reason, new RegExp(`${planted}.*a\\.ts.*2`));
});

/** Each way a branch could carry a key past the search. */
const HIDDEN: [what: string, make: (world: Toy) => Promise<unknown>][] = [
  [
    "a key the branch's own rules allow",
    (world) =>
      world.commit({
        'a.ts': LINE,
        '.gitleaks.toml': "[extend]\nuseDefault = true\n[[allowlists]]\npaths = ['''a\\.ts''']\n",
      }),
  ],
  ['a key with an allow comment', (world) => world.commit({ 'a.ts': `${LINE.trimEnd()} // gitleaks:allow\n` })],
  [
    'a key typed into a merge',
    async (world) => {
      await world.commit({ 'a.ts': 'one\n' });
      await world.git('switch', '-q', 'main');
      await world.commit({ 'b.ts': 'two\n' });
      await world.git('switch', '-q', 'work');
      await world.git('merge', '-q', '--no-commit', 'main');
      await world.commit({ 'c.ts': LINE });
    },
  ],
  ['a key in a file with a NUL byte', (world) => world.commit({ 'a.ts': `\0\n${LINE}` })],
  ['a key in a commit message', (world) => world.commit({}, `work\n\n${LINE}`)],
  [
    'a key behind a replaced commit',
    async (world) => {
      const planted = await world.commit({ 'a.ts': LINE });
      await world.git('switch', '-q', '-c', 'clean', 'main');
      const clean = await world.commit({ 'a.ts': 'one\n' });
      await world.git('switch', '-q', 'work');
      await world.git('replace', planted, clean);
    },
  ],
  [
    'a key typed into a merge of three',
    async (world) => {
      for (const name of ['left', 'right']) {
        await world.git('switch', '-q', '-c', name, 'main');
        await world.commit({ [name]: `${name}\n` });
      }
      await world.git('switch', '-q', 'work');
      await world.commit({ 'own': 'own\n' });
      await world.git('merge', '-q', '--no-commit', 'left', 'right');
      await world.commit({ 'c.ts': LINE });
    },
  ],
];

for (const [what, make] of HIDDEN) {
  test(`refused: ${what}`, { skip }, async (t) => {
    const world = await toy(t);
    await make(world);
    await refused(world, what);
  });
}

test('without the search program nothing is admitted, and the reason names it', async (t) => {
  const world = await toy(t);
  await world.commit({ 'a.ts': 'one\n' });
  const none = Object.fromEntries(Object.entries(world.env).filter(([name]) => name.toUpperCase() !== 'PATH'));
  const answer = await admit(world.top, 'main', 'work', { ...none, PATH: world.top });
  assert.ok(!answer.admitted, 'without the search program = merged, want refused');
  assert.match(answer.reason, /gitleaks/);
});
