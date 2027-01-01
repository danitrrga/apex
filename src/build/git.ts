// What the loop and the driver ask of git, as one interface: the real one is the default, and a test has one in memory.
import { resolve } from 'node:path';
import { run } from '../system/programs.ts';
import { compare, snapshot, stray } from './guard.ts';
import { makeWorktree, prepareWorktree, removeWorktree } from './worktrees.ts';

const git = (cwd: string, ...args: string[]) => run('git', ['-C', cwd, ...args]);

export interface Git {
  /** the commit of HEAD, or nothing when git cannot say */
  head(repo: string): Promise<string | undefined>;
  resolves(repo: string, ref: string): Promise<boolean>;
  /** the merge-base of `head` and the default branch, or nothing when there is no default branch here */
  base(repo: string, head: string): Promise<string | undefined>;
  /** the folder of the worktree that has `branch` checked out */
  worktreeOf(repo: string, branch: string): Promise<string | undefined>;
  /** ends a merge that was not finished */
  endMerge(checkout: string): Promise<void>;
  makeWorktree: typeof makeWorktree;
  prepareWorktree: typeof prepareWorktree;
  removeWorktree: typeof removeWorktree;
  snapshot: typeof snapshot;
  compare: typeof compare;
  stray: typeof stray;
}

/** what origin holds before the local branch of that name */
const DEFAULTS = ['refs/remotes/origin/HEAD', 'refs/remotes/origin/main', 'refs/remotes/origin/master', 'refs/heads/main', 'refs/heads/master'];

export const realGit: Git = {
  async head(repo) {
    const ran = await git(repo, 'rev-parse', 'HEAD');
    return ran.code === 0 ? ran.stdout.trim() : undefined;
  },
  resolves: async (repo, ref) => (await git(repo, 'rev-parse', '--verify', '--quiet', ref)).code === 0,
  async base(repo, head) {
    for (const ref of DEFAULTS) {
      const ran = await git(repo, 'merge-base', head, ref);
      if (ran.code === 0) return ran.stdout.trim();
    }
    return undefined;
  },
  async worktreeOf(repo, branch) {
    const listed = await git(repo, 'worktree', 'list', '--porcelain');
    if (listed.code !== 0) throw new Error(`git worktree list failed: ${listed.stderr.trim()}`);
    const found = listed.stdout.split(/\r?\n\r?\n/).find((block) => block.split(/\r?\n/).includes(`branch refs/heads/${branch}`));
    return found === undefined ? undefined : resolve(found.split(/\r?\n/)[0]!.slice('worktree '.length));
  },
  async endMerge(checkout) {
    if ((await git(checkout, 'rev-parse', '-q', '--verify', 'MERGE_HEAD')).code !== 0) return;
    const ended = await git(checkout, 'merge', '--abort');
    if (ended.code !== 0) throw new Error(`the merge that was cut cannot be ended: ${ended.stderr.trim()}`);
  },
  makeWorktree,
  prepareWorktree,
  removeWorktree,
  snapshot,
  compare,
  stray,
};
