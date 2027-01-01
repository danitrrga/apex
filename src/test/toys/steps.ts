// The judging commands in memory, over a git repository or the one of git.ts: what `apex wave` prints and the step files it leaves, in the
// form of the files of a finished run of Python. With git, a worktree of the toy Orca is a real one, so that there is work to merge.
import { existsSync, mkdirSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import type { Command } from '../../build/steps.ts';
import type { Host } from '../../orca/host.ts';
import type { ToyGitHub } from './github.ts';
import { run as program } from '../../system/programs.ts';

// not spawnSync: the cut cases run side by side
export async function git(cwd: string, ...args: string[]): Promise<{ code: number; out: string }> {
  const ran = await program('git', ['-C', cwd, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args]);
  return { code: ran.code, out: ran.stdout.trim() };
}

/** What the judging commands and the toy agents do with the work, on git or on the one in memory. */
export interface Work {
  head(repo: string): Promise<string | undefined>;
  /** nothing is uncommitted and no merge is open */
  clean(repo: string): Promise<boolean>;
  /** false: a conflict, and nothing is changed */
  merge(repo: string, branch: string): Promise<boolean>;
  branch(tree: string): Promise<string>;
  commit(tree: string, file: string, text: string): Promise<void>;
}

export const gitWork: Work = {
  head: async (repo) => (await git(repo, 'rev-parse', 'HEAD')).out,
  clean: async (repo) =>
    !(await git(repo, 'status', '--porcelain', '-uno')).out && (await git(repo, 'rev-parse', '-q', '--verify', 'MERGE_HEAD')).code !== 0,
  async merge(repo, branch) {
    if (!(await git(repo, 'merge', '--no-ff', '--no-edit', '-q', `refs/heads/${branch}`)).code) return true;
    await git(repo, 'merge', '--abort');
    return false;
  },
  branch: async (tree) => (await git(tree, 'branch', '--show-current')).out,
  async commit(tree, file, text) {
    writeFileSync(join(tree, file), text);
    await git(tree, 'add', file);
    await git(tree, 'commit', '-q', '-m', text.trim());
  },
};

/** The host, with workspaces that git makes. */
export function withWorktrees(host: Host, repo: string, folder: string): Host {
  return {
    ...host,
    async workspaceCreate({ name, base, branch }) {
      const path = join(folder, name);
      if ((await git(repo, 'worktree', 'add', '-q', '-b', branch!, path, base)).code) throw new Error(`no worktree ${name}`);
      return { id: path, path, branch: branch!, head: base };
    },
    workspaceAt: async (path) => (existsSync(path) ? path : undefined),
    async workspaceRemove(id) {
      await git(repo, 'worktree', 'remove', id);
      return { branchDeleted: false };
    },
  };
}

export interface Plan {
  /** the tasks of each wave */
  waves: string[][];
  /** the first final merge has a red check */
  red?: boolean;
  /** what the reviews find, one entry for each look that finds something */
  findings?: number;
  /** a council seat of another agent sits beside the reviewer */
  council?: boolean;
}

export class ToySteps {
  /** the rounds that were given for a failure that is not mechanical */
  rounds = 0;
  cap = 3;
  calls: string[][] = [];
  looks = 0;
  private units = 0;
  private reds = 0;
  repo: string;
  apex: string;
  part: string;
  plan: Plan;
  work: Work;
  /** where `wave merge --final` opens the pull request */
  hub?: ToyGitHub;

  constructor(repo: string, apex: string, part: string, plan: Plan, work = gitWork) {
    this.work = work;
    this.repo = repo;
    this.apex = apex;
    this.part = part;
    this.plan = plan;
  }

  count(...words: string[]): number {
    return this.calls.filter((call) => words.every((word, i) => call[i] === word)).length;
  }

  command: Command = async (words, files) => {
    this.calls.push(words);
    const { code, result } = await this.answer(words);
    writeFileSync(files.stdout, typeof result === 'string' ? result : `${JSON.stringify(result)}\n`);
    writeFileSync(files.stderr, '');
    return { pid: 4_000_000, ended: Promise.resolve(code) };
  };

  private brief(run: string, name: string): string {
    const path = join(this.apex, 'runs', run, 'briefs', `${name}.md`);
    mkdirSync(dirname(path), { recursive: true });
    // the real commands refuse to write over a brief
    writeFileSync(path, `the brief ${name}\n`, { flag: 'wx' });
    return path;
  }

  private async answer(words: string[]): Promise<{ code: number; result: object | string }> {
    if (words[0] === 'rounds') return { code: 0, result: `rounds ${this.rounds}/${this.cap}\n` };
    const verb = words[1]!;
    const value = (name: string) => (words.includes(name) ? words[words.indexOf(name) + 1] : undefined);
    const list = (name: string) => {
      const from = words.indexOf(name) + 1;
      if (!from) return [];
      const end = words.findIndex((word, i) => i >= from && word.startsWith('--'));
      return words.slice(from, end < 0 ? undefined : end);
    };
    if (verb === 'new') return { code: 0, result: await this.args(value('--part-dir')!, value('--branch')!, value('--from')) };
    if (verb === 'close') return { code: 0, result: 'Parcel: medium\nrecord: valid\n' };
    const run = value('--run')!;
    const head = () => this.work.head(this.repo);
    let step = verb;
    let args: Record<string, unknown> = { part_dir: value('--part-dir'), run };
    let code = 0;
    let result: Record<string, unknown>;
    if (verb === 'merge') {
      step = 'integrate';
      const branches = list('--branches');
      const findings = value('--findings')?.split(',') ?? [];
      args = { ...args, branches, findings, final: words.includes('--final'), update: words.includes('--update') };
      // a checkout that is not clean is refused before anything, and leaves no file
      if (!(await this.work.clean(this.repo))) {
        return { code: 2, result: '' };
      }
      result = { ok: true, head: await head(), merged: [], conflict: null, remaining: [], findings_check: { ok: true, problems: [], open: [] } };
      for (const [i, branch] of branches.entries()) {
        if (!(await this.work.merge(this.repo, branch))) {
          const unit = `resolve-${++this.units}`;
          Object.assign(result, {
            ok: false, next: 'resolve', why: `the branch ${branch} conflicts`, unit, brief: this.brief(run, unit),
            conflict: { branch, files: ['shared'] }, remaining: branches.slice(i + 1),
          });
          break;
        }
        (result.merged as string[]).push(branch);
      }
      if (result.ok && args.final && this.plan.red && !this.reds++) {
        const unit = `fix-${++this.units}`;
        Object.assign(result, { ok: false, next: 'fix', why: 'checks_quick failed with exit 1', unit, brief: this.brief(run, unit) });
      }
      result.head = await head();
      // as ci_gate.py does, when there is none for the branch
      if (result.ok && args.final && this.hub) {
        const branch = await this.work.branch(this.repo);
        if (!this.hub.pulls.some((pull) => pull.headRefName === branch)) {
          this.hub.pulls.push({ number: 5, url: 'u', state: 'OPEN', isDraft: true, headRefName: branch, headRefOid: 'x', baseRefName: 'main', isCrossRepository: false });
        }
      }
      if (result.ok) Object.assign(result, { next: args.final ? 'review' : 'wave', verify: { ran: !!args.final, rc: args.final ? 0 : null, line: 'ok' } });
      code = result.ok ? 0 : 1;
    } else if (verb === 'fix') {
      step = 'fix-round';
      const mechanical = words.includes('--mechanical');
      const why = readFileSync(value('--why-file')!, 'utf8');
      args = { part_dir: value('--part-dir'), why, mechanical };
      const ok = mechanical || this.rounds < this.cap;
      if (ok && !mechanical) this.rounds++;
      result = { ok, rounds: `${this.rounds}/${this.cap}`, why };
      code = ok ? 0 : 1;
    } else if (verb === 'report') {
      const line = value('--line')!;
      args = { ...args, unit: value('--unit'), line };
      const path = line.split(' ')[1]!;
      const report = existsSync(path) ? JSON.parse(readFileSync(path, 'utf8')) : undefined;
      result = line.startsWith('done ') && report
        ? { next: 'merge', branch: report.branch, why: '' }
        : { next: 'retry', why: `${value('--unit')} failed`, last: { status: 'failed', reason: line } };
    } else if (verb === 'review') {
      const unit = `r${this.count('wave', 'review')}`;
      args = { ...args, from: value('--from'), to: value('--to'), security: false };
      const reviewers: object[] = [{ role: 'reviewer', unit, brief: this.brief(run, unit) }];
      if (this.plan.council) reviewers.unshift({ role: 'reviewer', unit: `${unit}-council`, brief: this.brief(run, `${unit}-council`), seat: 'council' });
      result = { reviewers, parcel: { severity: 'medium' }, to: value('--to') };
    } else {
      args = { ...args, report: list('--report'), verdicts: null };
      if (this.looks++ < (this.plan.findings ?? 0)) {
        const unit = `fix-${++this.units}`;
        result = {
          next: 'fix', why: `finding ${this.looks}`, ids: [`r${this.looks}-F1`], unit, brief: this.brief(run, unit), head: await head(), items: [1], fix: [1],
        };
      } else result = { next: 'done', record: [], items: [], fix: [] };
    }
    const folder = join(this.apex, 'runs', run);
    mkdirSync(folder, { recursive: true });
    const n = 1 + Math.max(0, ...readdirSync(folder).map((name) => Number(/^(\d+)-/.exec(name)?.[1] ?? 0)));
    writeFileSync(join(folder, `${n}-${step}.json`), JSON.stringify({ step, exit: code, args, result }));
    return { code, result };
  }

  private async args(partDir: string, branch: string, from: string | undefined): Promise<object> {
    const base = (await this.work.head(this.repo))!;
    const run = `01-toy-${base.slice(0, 7)}-${this.count('wave', 'new')}${from === 'close' ? '-close' : ''}`;
    const waves = this.plan.waves.map((tasks, i) => ({
      n: i + 1,
      serial: false,
      tasks: tasks.map((id) => ({ id, type: 'feature', size: 'normal', ui: false, files: [id], brief: this.brief(run, id), trailer: `01-toy/${id}` })),
    }));
    return {
      run, cap: 2, part_dir: partDir, phase_dir: partDir, checkout: realpathSync.native(this.repo), branch, base,
      models: {
        executor: Object.fromEntries(this.plan.waves.flat().map((id) => [id, 'sonnet'])), fixer: 'sonnet', reviewer: 'opus',
        council: 'opus', review_verifier: 'sonnet', security_reviewer: 'opus',
      },
      agents: { executor: 'claude', reviewer: 'claude', council: this.plan.council ? 'antigravity' : 'claude', 'review-verifier': 'claude', 'security-reviewer': 'claude' },
      waves: from === 'close' ? [] : waves, done: [], fix: null, base_fix: null, from: from ?? null,
    };
  }
}
