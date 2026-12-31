// Rules read from the source of src/, as tests/test_single_writer.py and tests/test_apex_dir.py read them for Python: who may
// start programs, merge, push, rebase or reset, which imports are allowed, and that no force is ever used.
//
// Control, with the force rule switched off: found nothing, want src/build/x.ts:1
// Control, with no word excused: found src/build/x.ts:1: merges without a row in the table, want nothing, for ['wave', 'merge']
// Control, with every word before it taken as an excuse: gh pr merge = found nothing, want src/build/x.ts:1
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join, posix, sep } from 'node:path';
import { test } from 'node:test';

const SRC = join(import.meta.dirname, '..');

type Does = 'starts programs' | 'merges' | 'pushes' | 'rebases' | 'resets' | 'asks where .git is';

/** Who may do what, by path under src/. Only places that exist: a row whose place no longer does it is red. */
const TABLE: { file: string; does: Does }[] = [
  { file: 'test/run.ts', does: 'starts programs' },
  { file: 'system/programs.ts', does: 'starts programs' },
  { file: 'system/processes.ts', does: 'starts programs' },
  { file: 'core/apex-folder.ts', does: 'asks where .git is' },
];

// These work in repositories of their own, so the git rows are not asked of them. Force is.
const OWN_REPOSITORIES = /^(test|faults|live)\//;
const GIT_WORDS = new Map<string, Does>([['merge', 'merges'], ['push', 'pushes'], ['rebase', 'rebases'], ['reset', 'resets']]);
const GIT_LINE = /\b(?:git\s+(?:-\S+\s+(?:[^-\s]\S*\s+)?)*|gh\s+pr\s+)(merge|push|rebase|reset)\b(?!-)(?!(?<=merge)\s+--abort\b)/g;
const FORCE_LINE = /\bgit\b[^\n]*\s(?:--force[\w-]*|--mirror|-f\b|\+(?:refs\/|HEAD\b|[\w./-]+:))/;
// as one argument of a call or one element of a list
const FORCE_ARGUMENT = /^\+(?:refs\/|HEAD\b|[\w./-]+:)/;
// the same, in a call of git alone: other programs have an `-f` of their own
const FORCE_LETTER = /^-(?=[a-z]{1,3}$)[a-z]*f/;
const FORCE_ANYWHERE = /^(?:--force|--mirror)/;

interface Token {
  kind: 'word' | 'punct' | 'text';
  value: string;
  line: number;
}

// after one of these a `/` begins a regular expression and does not divide
const BEFORE_REGEX = /^(?:[(,=:[!&|?{};+\-*%^~<>]|return|typeof|case|of|in|yield|await|else|do|delete|void|throw|new)?$/;

/** Words, punctuation and string texts; comments and regular expressions are left out. A template is one text, each `${}` an X. */
function tokens(source: string): Token[] {
  const found: Token[] = [];
  let at = 0;
  let line = 1;
  const take = (pattern: RegExp): string | undefined => {
    pattern.lastIndex = at;
    const match = pattern.exec(source)?.[0];
    if (match === undefined) return undefined;
    at += match.length;
    line += match.split('\n').length - 1;
    return match;
  };
  const code = (inTemplate: boolean): void => {
    let depth = 0;
    let last = '';
    while (at < source.length) {
      if (take(/\s+|\/\/[^\n]*|\/\*[\s\S]*?\*\//y)) continue;
      const start = line;
      const quoted = take(/'(?:\\[\s\S]|[^'\\\n])*'|"(?:\\[\s\S]|[^"\\\n])*"/y);
      if (quoted) {
        found.push({ kind: 'text', value: quoted.slice(1, -1), line: start });
        last = quoted;
      } else if (take(/`/y)) {
        const template: Token = { kind: 'text', value: '', line: start };
        found.push(template);
        for (;;) {
          template.value += take(/(?:\\[\s\S]|\$(?!\{)|[^`\\$])+/y) ?? '';
          if (!take(/\$\{/y)) break;
          template.value += 'X';
          code(true);
        }
        take(/`/y);
        last = '`';
      } else if (BEFORE_REGEX.test(last) && take(/\/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\[\n])+\/[a-z]*/y)) {
        last = '/x/';
      } else {
        const word = take(/[\p{ID_Continue}$]+/uy);
        const value = word ?? source[at++]!;
        if (inTemplate && value === '}' && depth === 0) return;
        if (value === '{') depth++;
        if (value === '}') depth--;
        found.push({ kind: word ? 'word' : 'punct', value, line: start });
        last = value;
      }
    }
  };
  code(false);
  return found;
}

/** Whether the token at `at` is inside a call of git: `git(…)`, or a call whose first argument is 'git'. */
function inGitCall(read: Token[], at: number): boolean {
  let closed = 0;
  for (let i = at - 1; i >= 0; i--) {
    const { kind, value } = read[i]!;
    if (kind !== 'punct') continue;
    if (value === ')') closed++;
    else if (value === '(') {
      if (closed) closed--;
      else if (read[i - 1]?.value === 'git' || read[i + 1]?.value === 'git') return true;
    }
  }
  return false;
}

/** Whether the `:` at `at` answers a `?` of the same call, and so is not the one of an object or a type. */
function ofCondition(read: Token[], at: number): boolean {
  const punct = (i: number) => (read[i]?.kind === 'punct' ? read[i]!.value : '');
  let closed = 0;
  for (let i = at - 1; i >= 0; i--) {
    const value = punct(i);
    if (/^[)\]}]$/.test(value)) closed++;
    else if (/^[([{]$/.test(value)) {
      if (!closed) return false;
      closed--;
    } else if (!closed && /^[,;]$/.test(value)) return false;
    // not `?.`, `??` or the `?:` of an optional name
    else if (!closed && value === '?' && punct(i - 1) !== '?' && !/^[.:?]$/.test(punct(i + 1))) return true;
  }
  return false;
}

/**
 * Whether the word at `at` is not one for git: the first text of its list says that it is a word of `apex wave` or of
 * `git remote`, or it is a merge that `--abort` only ends.
 */
function notForGit(read: Token[], at: number): boolean {
  if (read[at]!.value === 'merge' && read[at + 2]?.value === '--abort') return true;
  let closed = 0;
  let first: string | undefined;
  for (let i = at - 1; i >= 0; i--) {
    const { kind, value } = read[i]!;
    if (kind === 'text' && !closed) first = value;
    if (kind !== 'punct') continue;
    if (/^[)\]}]$/.test(value)) closed++;
    else if (/^[([{]$/.test(value)) {
      if (!closed) break;
      closed--;
    }
  }
  return first === 'wave' || first === 'remote';
}

interface Source {
  path: string;
  text: string;
}

/** Every break of a rule in `files`, each as `src/<path>:<line>: <what>`, the rows of `table` allowing what they name. */
function broken(files: Source[], table: typeof TABLE): string[] {
  const found: string[] = [];
  const used = new Set<object>();
  for (const { path, text } of files) {
    const read = tokens(text);
    const say = (line: number, what: string) => found.push(`src/${path}:${line}: ${what}`);
    const act = (line: number, does: Does) => {
      const row = table.find((r) => r.file === path && r.does === does);
      if (row) used.add(row);
      else say(line, `${does} without a row in the table`);
    };
    const imported = (specifier: Token, typeOnly: boolean) => {
      const name = specifier.value;
      const inside = /^\.\.?\//.test(name) && !posix.join(posix.dirname(path), name).startsWith('..');
      if (!name.startsWith('node:') && !inside) say(specifier.line, `imports ${name}: only node: and files of src/`);
      if (!typeOnly && /^node:(child_process|cluster)$/.test(name)) act(specifier.line, 'starts programs');
    };
    let statement = '';
    read.forEach((token, i) => {
      const before = read[i - 1];
      const next = read[i + 1];
      if (token.kind === 'word') {
        if ((token.value === 'import' || token.value === 'export') && before?.value !== '.') {
          statement = next?.value === 'type' ? 'type' : '';
          if (next?.kind === 'text') imported(next, false);
          if (token.value === 'import' && next?.value === '(') {
            const specifier = read[i + 2];
            if (specifier?.kind === 'text' && read[i + 3]?.value === ')') imported(specifier, false);
            else say(token.line, 'imports what cannot be read from the source');
          }
        }
        if (token.value === 'from' && next?.kind === 'text') imported(next, statement === 'type');
        if (/^(require|createRequire|getBuiltinModule|binding)$/.test(token.value) && next?.value === '(') {
          say(token.line, `imports through ${token.value}`);
        }
        if (token.value === 'execve' && next?.value === '(') act(token.line, 'starts programs');
        return;
      }
      if (token.kind !== 'text') return;
      // `?` and `:`: a condition chooses it
      const argument = /^[([,?]$/.test(before?.value ?? '') || (before?.value === ':' && ofCondition(read, i - 1));
      const short = argument && FORCE_LETTER.test(token.value) && inGitCall(read, i);
      if (FORCE_ANYWHERE.test(token.value) || FORCE_LINE.test(token.value) || (argument && FORCE_ARGUMENT.test(token.value)) || short) {
        say(token.line, 'uses force');
      }
      if (OWN_REPOSITORIES.test(path)) return;
      if (token.value.includes('--git-common-dir')) act(token.line, 'asks where .git is');
      const word = argument ? GIT_WORDS.get(token.value) : undefined;
      if (word && !notForGit(read, i)) act(token.line, word);
      for (const match of token.value.matchAll(GIT_LINE)) act(token.line, GIT_WORDS.get(match[1]!)!);
    });
  }
  for (const row of table) {
    if (!used.has(row)) found.push(`src/${row.file}: the table says it ${row.does}, and it does not`);
  }
  return found;
}

function sources(): Source[] {
  return readdirSync(SRC, { recursive: true, encoding: 'utf8' })
    .map((path) => path.split(sep).join('/'))
    .filter((path) => /\.(ts|mts|cts|js|mjs|cjs)$/.test(path) && !path.startsWith('node_modules/'))
    .map((path) => ({ path, text: readFileSync(join(SRC, path), 'utf8') }));
}

test('the source of src/ keeps the rules', () => {
  const files = sources();
  console.log(`source rules: read ${files.length} file(s)`);
  assert.ok(files.length, 'no source file was read');
  assert.deepEqual(broken(files, TABLE), []);
});

// Each case is one file of a toy src/: the line that must be named, or none. The forced words are put together here,
// because this file is read by the rule too.
const F = '-' + '-force';
const CASES: [path: string, text: string, line?: number, rows?: typeof TABLE][] = [
  // the row allows the push, so the force is all that is left to find
  ['build/x.ts', `run('git push ${F}')`, 1, [{ file: 'build/x.ts', does: 'pushes' }]],
  ['test/x.ts', `git(top, 'push', '${F}')`, 1],
  ['faults/x.ts', `git(top, 'push', '${F}-with-lease=x')`, 1],
  ['live/x.ts', 'run(`git -C ${dir} push ' + F + '`)', 1],
  ['build/x.ts', `git(top, 'clean', '${'-'}fd')`, 1],
  ['test/x.ts', `git(top, 'fetch', '${'+'}refs/heads/a:refs/heads/a')`, 1],
  ['build/x.ts', "git(top, 'push', 'origin')", 1],
  // a condition chooses the word. Seen red: found nothing, want src/build/x.ts:1
  ['build/x.ts', "git(top, last ? 'push' : 'fetch')", 1],
  ['build/x.ts', "git(top, first ? 'fetch' : 'push')", 1],
  ['build/x.ts', "git(top, here ? '.' : 'push')", 1],
  // the `:` of an object or a type chooses nothing. Seen red: found src/build/x.ts:1, want nothing
  ['build/x.ts', "const r = { next: 'merge' };"],
  ['build/x.ts', "type R = {\n  next: 'merge' | 'retry';\n};"],
  ['build/x.ts', "interface R { done?: boolean; next?: 'merge' }"],
  ['build/x.ts', "const r = ok ? { next: 'merge' } : f(a?.b ?? c, { next: 'push' });"],
  ['build/x.ts', "const args = [\n  'merge',\n];", 2],
  ['build/x.ts', "git(top, 'rebase', 'main')", 1],
  ['build/x.ts', "git(top, 'reset', '--hard')", 1],
  ['build/x.ts', "run('git -C x merge b')", 1],
  ['build/x.ts', "run('gh pr merge 1 --auto')", 1],
  ['build/x.ts', "const a = `\n${ run('git rebase main') }`;", 2],
  ['build/x.ts', "const a = /'/;\ngit(top, 'push');", 2],
  ['build/x.ts', "import { spawn } from 'node:child_process';", 1],
  ['build/x.ts', "const c = await import('node:child_process');", 1],
  ['build/x.ts', "export { fork } from 'node:cluster';", 1],
  ['build/x.ts', 'process.execve(path);', 1],
  ['build/x.ts', "import x from 'typescript';", 1],
  ['build/x.ts', "import 'fs';", 1],
  ['build/x.ts', "import y from '../../lib/y.ts';", 1],
  ['build/x.ts', 'await import(name);', 1],
  ['build/x.ts', "const y = require('node:fs');", 1],
  ['build/x.ts', "git(top, 'clean', '-f')", 1],
  ['test/x.ts', "run('git', ['checkout', '-f'], { cwd: top })", 1],
  ['test/x.ts', "git(join(a, b), ...['checkout', '-f'])", 1],
  // the short letter is another program's own word. Seen red: found src/build/x.ts:1, want nothing
  ['build/x.ts', "run('gh', ['api', '-f', 'name=value'])"],
  ['test/x.ts', "git(top, 'fetch'); run('gh', ['api', '-f', 'name=value'])"],
  ['test/x.ts', "git(top, 'merge', 'b')"],
  ['build/x.ts', "// git push\n/* git(top, 'merge') */"],
  ['build/x.ts', "if (outcome === 'merge') list.push(1);"],
  ['build/x.ts', "git(top, 'merge-base', 'a', 'b'); run('git merge-tree a b');"],
  // a word of an apex command or of `git remote` is not git's own, and neither is the end of a cut merge
  ['build/x.ts', "apex(['wave', 'merge', '--final']);"],
  ['build/x.ts', "git(top, 'remote', 'show', 'push');"],
  ['build/x.ts', "git(top, 'merge', '--abort'); run('git merge --abort');"],
  ['build/x.ts', "git(top, 'merge', 'b', '--abort');", 1],
  ['build/x.ts', "git(top, 'rebase', '--abort');", 1],
  ['build/x.ts', "apex(['wave', 'x']); git(top, 'merge', 'b');", 1],
  ['build/x.ts', "git(top, 'rev-parse', '--git-common-dir');", 1],
  ['build/x.ts', "import type { ChildProcess } from 'node:child_process';"],
  ['build/x.ts', "import { join } from 'node:path';\nimport y from './y.ts';\nconst z = Array.from('ab');"],
];

test('each rule names the file and the line', () => {
  for (const [path, text, line, rows = []] of CASES) {
    const found = broken([{ path, text }], rows);
    const got = found.map((message) => message.split(': ')[0]);
    const want = line === undefined ? [] : [`src/${path}:${line}`];
    assert.deepEqual([...new Set(got)], want, `found ${found.join(', ') || 'nothing'}, want ${want[0] ?? 'nothing'}, in: ${text}`);
  }
});

test('gh merges a pull request, whatever word stands before', () => {
  const found = broken([{ path: 'build/x.ts', text: "gh(['pr', 'merge', '1']);" }], []);
  assert.deepEqual(found, ['src/build/x.ts:1: merges without a row in the table'], `gh pr merge = found ${found.join(', ') || 'nothing'}, want src/build/x.ts:1`);
});

test('a row whose place is gone, or no longer does it, is red', () => {
  const row = { file: 'build/x.ts', does: 'pushes' as const };
  assert.equal(broken([{ path: 'build/x.ts', text: "git(top, 'push')" }], [row]).length, 0);
  for (const files of [[], [{ path: 'build/x.ts', text: 'export {};' }]]) {
    assert.deepEqual(broken(files, [row]), ['src/build/x.ts: the table says it pushes, and it does not']);
  }
});
