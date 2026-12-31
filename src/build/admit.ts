// What may enter the branch that is pushed: every commit a branch brings is searched with gitleaks, as the `gitleaks` job of
// ci.yml searches a pull request. Nothing the branch itself brings decides how it is searched, and no value of a secret is told.
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { apexFolder } from '../core/apex-folder.ts';
import { programFile, run } from '../system/programs.ts';

export interface Hit {
  commit: string;
  /** `commit message` for one found there, with the line in the message */
  file: string;
  line: number;
  rule: string;
}

export type Admission = { admitted: true; commits: number } | { admitted: false; reason: string; hits: Hit[] };

// an exit code of its own, so that gitleaks failing (1) is never read as a finding, or as none
const FOUND = 9;

/** Whether what `head` has and `base` has not may be pushed. A search that could not be made is an error or a refusal. */
export async function admit(cwd: string, base: string, head: string, env: NodeJS.ProcessEnv = process.env): Promise<Admission> {
  const refuse = (reason: string, hits: Hit[] = []): Admission => ({ admitted: false, reason, hits });
  // a replaced commit is read as it is pushed, not as its replacement
  const where = { ...env, GIT_NO_REPLACE_OBJECTS: '1' };
  try {
    programFile('gitleaks', where);
  } catch {
    return refuse('gitleaks is not installed, or not on PATH: nothing is searched for secrets without it');
  }

  const git = async (...args: string[]) => {
    const ran = await run('git', ['-C', cwd, ...args], { env: where });
    if (ran.code !== 0) throw new Error(`git ${args[0]} failed: ${ran.stderr.trim()}`);
    return ran.stdout;
  };
  const sha = async (name: string) => (await git('rev-parse', '--verify', '--end-of-options', `${name}^{commit}`)).trim();
  const from = await sha(base);
  const range = `${from}..${await sha(head)}`;

  // git shows what was typed while merging two branches, and nothing of what was typed in a merge of more
  const octopus = (await git('rev-list', '--min-parents=3', range)).split('\n')[0];
  if (octopus) return refuse(`commit ${octopus} merges more than two branches, which cannot be searched`);
  // hash, NUL, message, NUL
  const log = (await git('log', '--format=%H%x00%B%x00', range)).split('\0');

  const folder = await mkdtemp(join(tmpdir(), 'apex-admit-'));
  try {
    // the rules of the base: the checkout's, and so the branch's own, are never read
    const rules = await run('git', ['-C', cwd, 'show', `${from}:.gitleaks.toml`], { env: where });
    const config = join(folder, 'gitleaks.toml');
    await writeFile(config, rules.code === 0 ? rules.stdout : '[extend]\nuseDefault = true\n');

    const search = async (what: string[], input?: string): Promise<Hit[]> => {
      const how = ['--redact', '--no-banner', '--ignore-gitleaks-allow', '--config', config, '--gitleaks-ignore-path', folder];
      const report = ['--report-format', 'json', '--report-path', '-', '--exit-code', String(FOUND)];
      const ran = await run('gitleaks', [...what, ...how, ...report], { cwd: folder, env: where, input, timeoutMs: 600_000 });
      // gitleaks tells an error of its git as "[git] ..." and goes on to exit 0
      if ((ran.code !== 0 && ran.code !== FOUND) || ran.stderr.includes('[git] ')) {
        throw new Error(`gitleaks could not search ${range}: ${ran.stderr.trim()}`);
      }
      const found = JSON.parse(ran.stdout) as { Commit: string; File: string; StartLine: number; RuleID: string }[];
      return found.map((f) => ({ commit: f.Commit, file: f.File, line: f.StartLine, rule: f.RuleID }));
    };

    // --text: a file with a NUL byte is read too. --remerge-diff: so is what a merge commit changed itself
    const options = `--log-opts=--text --remerge-diff --no-ext-diff --no-textconv --src-prefix=a/ --dst-prefix=b/ ${range}`;
    // the git folder, not the checkout: gitleaks takes an ignore file from the folder it is pointed at
    const hits = await search(['git', options, (await apexFolder(cwd)).git]);
    // `gitleaks git` reads no commit message, and a push carries each
    for (let i = 0; i + 1 < log.length; i += 2) {
      const inMessage = await search(['stdin'], log[i + 1]);
      hits.push(...inMessage.map((hit) => ({ ...hit, commit: log[i]!.trim(), file: 'commit message' })));
    }
    if (!hits.length) return { admitted: true, commits: (log.length - 1) / 2 };
    return refuse(hits.map((h) => `secret in commit ${h.commit}, ${h.file}, line ${h.line} (${h.rule})`).join('\n'), hits);
  } finally {
    await rm(folder, { recursive: true, force: true, maxRetries: 10 });
  }
}
