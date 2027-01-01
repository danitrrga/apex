// Git in memory, for the tests whose point is not git: commits, branches and worktrees as plain data. A worktree is a real
// folder, since an agent writes its report there, and nothing in it is ever a file of git.
import { mkdirSync, realpathSync, rmSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';
import type { Git } from '../../build/git.ts';
import type { Host } from '../../orca/host.ts';
import type { Work } from './steps.ts';

interface Commit {
  parents: string[];
  files: Record<string, string>;
}

export class MemoryGit implements Git, Work {
  private commits = new Map<string, Commit>();
  private branches = new Map<string, string>();
  /** the branch each folder has checked out */
  private trees = new Map<string, string>();

  private key(path: string): string {
    let whole = resolve(path);
    try {
      whole = realpathSync.native(whole);
    } catch {
      // a folder that is gone keeps the name it was asked by
    }
    return process.platform === 'win32' ? whole.toLowerCase() : whole;
  }

  private add(parents: string[], files: Record<string, string>): string {
    const sha = (this.commits.size + 1).toString(16).padStart(8, '0').padEnd(40, '0');
    this.commits.set(sha, { parents, files });
    return sha;
  }

  private history(from: string): Set<string> {
    const seen = new Set<string>();
    const next = [from];
    for (let sha = next.shift(); sha; sha = next.shift()) {
      if (seen.has(sha)) continue;
      seen.add(sha);
      next.push(...this.commits.get(sha)!.parents);
    }
    return seen;
  }

  private sha(repo: string, ref: string): string | undefined {
    if (this.commits.has(ref)) return ref;
    const branch = ref === 'HEAD' ? this.trees.get(this.key(repo)) : ref.replace(/^refs\/heads\//, '');
    return this.branches.get(branch ?? '');
  }

  /** A repository at `path` with one commit, on `branch`. */
  init(path: string, branch: string, files: Record<string, string> = {}): void {
    this.trees.set(this.key(path), branch);
    this.branches.set(branch, this.add([], files));
  }

  /** origin holds `branch` as it is now. */
  pushed(branch: string): void {
    this.branches.set(`refs/remotes/origin/${branch}`, this.branches.get(branch)!);
  }

  files(repo: string): Record<string, string> {
    return this.commits.get(this.sha(repo, 'HEAD')!)!.files;
  }

  count(repo: string): number {
    return this.history(this.sha(repo, 'HEAD')!).size;
  }

  async branch(tree: string): Promise<string> {
    return this.trees.get(this.key(tree))!;
  }

  async commit(tree: string, file: string, text: string): Promise<void> {
    const at = this.sha(tree, 'HEAD')!;
    this.branches.set(await this.branch(tree), this.add([at], { ...this.commits.get(at)!.files, [file]: text }));
  }

  /** As `git merge --no-ff`: false when both sides changed a file, and then nothing is changed. */
  async merge(repo: string, branch: string): Promise<boolean> {
    const [ours, theirs] = [this.sha(repo, 'HEAD')!, this.sha(repo, branch)!];
    const mine = this.history(ours);
    if (mine.has(theirs)) return true;
    const base = [...this.history(theirs)].find((sha) => mine.has(sha))!;
    const was = this.commits.get(base)!.files;
    const [a, b] = [this.commits.get(ours)!.files, this.commits.get(theirs)!.files];
    const files = { ...a };
    for (const [file, text] of Object.entries(b)) {
      if (text === was[file]) continue;
      if (a[file] !== was[file] && a[file] !== text) return false;
      files[file] = text;
    }
    this.branches.set(await this.branch(repo), this.add([ours, theirs], files));
    return true;
  }

  async clean(): Promise<boolean> {
    return true;
  }

  async head(repo: string): Promise<string | undefined> {
    return this.sha(repo, 'HEAD');
  }

  async resolves(repo: string, ref: string): Promise<boolean> {
    return this.sha(repo, ref) !== undefined;
  }

  async base(repo: string, head: string): Promise<string | undefined> {
    const main = this.branches.get('main');
    if (!main) return undefined;
    const mine = this.history(this.sha(repo, head)!);
    return [...this.history(main)].find((sha) => mine.has(sha));
  }

  async worktreeOf(_repo: string, branch: string): Promise<string | undefined> {
    return [...this.trees].find(([, checkedOut]) => checkedOut === branch)?.[0];
  }

  async endMerge(): Promise<void> {}

  /** The host, with workspaces that are folders under `folder`. */
  host(host: Host, folder: string): Host {
    return {
      ...host,
      workspaceCreate: async ({ repo, name, base, branch }) => {
        const head = this.sha(repo, base);
        if (!head || this.branches.has(branch!)) throw new Error(`no worktree ${name}`);
        const path = join(folder, name);
        mkdirSync(path, { recursive: true });
        this.branches.set(branch!, head);
        this.trees.set(this.key(path), branch!);
        return { id: path, path, branch: branch!, head };
      },
      workspaceNamed: async (name, path) =>
        [...this.trees.keys()].includes(this.key(path)) && basename(path).toLowerCase() === name.toLowerCase() ? path : undefined,
      workspaceRemove: async (id) => {
        this.trees.delete(this.key(id));
        rmSync(id, { recursive: true, force: true, maxRetries: 10 });
        return { branchDeleted: false };
      },
    };
  }

  makeWorktree: Git['makeWorktree'] = async (host, records, save, { repoCheckout, name, base, branch, role, unit, attempt, comment }) => {
    const record = { path: null as string | null, branch, id: null as string | null, role, unit, attempt };
    records.push(record);
    await save();
    const made = await host.workspaceCreate({ repo: repoCheckout, name, base, branch, comment });
    Object.assign(record, { path: realpathSync.native(made.path), id: made.id });
    await save();
    return record;
  };

  async prepareWorktree(): Promise<void> {}

  removeWorktree: Git['removeWorktree'] = async (host, { path, id, branch }, repoCheckout) => {
    if (!path || !id) return { removed: false, notes: [`no workspace is known for the branch ${branch}: one may be left over`] };
    const tip = this.branches.get(branch!);
    if (tip && !this.history(this.sha(repoCheckout, 'HEAD')!).has(tip)) return { removed: false, notes: [`${path} kept: its work is not merged`] };
    await host.workspaceRemove(id);
    this.branches.delete(branch!);
    return { removed: true, notes: [] };
  };

  snapshot: Git['snapshot'] = async (_repo, phase) => ({ config: {}, hooksPath: '', hooks: {}, phase, refs: {} });

  async compare(): Promise<string[]> {
    return [];
  }

  async stray(worktree: string, head: string): Promise<string[]> {
    return this.sha(worktree, 'HEAD') === head ? [] : ['HEAD moved'];
  }
}
