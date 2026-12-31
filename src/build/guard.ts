// referent: apex lib/apex/execute/guard.py: what a worker may not change in the git setup it shares with the run, and what a
// reading seat may not leave behind, rewritten. It detects a change, it cannot prevent one.
import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { apexFolder } from '../core/apex-folder.ts';
import { run } from '../system/programs.ts';

export interface Snapshot {
  config: Record<string, string[]>;
  hooksPath: string;
  /** the hash of each hook file, or null for one that cannot be read */
  hooks: Record<string, string | null>;
  phase: string;
  /** the sha of the phase branch, and of each default branch that exists */
  refs: Record<string, string>;
}

const git = (cwd: string, ...args: string[]) => run('git', ['-C', cwd, ...args]);

async function gitOut(cwd: string, ...args: string[]): Promise<string> {
  const ran = await git(cwd, ...args);
  return ran.code === 0 ? ran.stdout.trim() : '';
}

const shaOf = (repo: string, ref: string) => gitOut(repo, 'rev-parse', '--verify', '--quiet', `${ref}^{commit}`);

/** The entries of the shared config, without the `branch.<name>.base` lines that Orca writes for every worktree. */
async function configOf(repo: string, common: string): Promise<Record<string, string[]>> {
  const ran = await git(repo, 'config', '--file', join(common, 'config'), '--list', '-z');
  if (ran.code !== 0) throw new Error(`the shared git config cannot be read: ${ran.stderr.trim()}`);
  const entries: Record<string, string[]> = {};
  for (const item of ran.stdout.split('\0').filter(Boolean)) {
    const [key = '', ...value] = item.split('\n');
    if (/^branch\..+\.base$/.test(key)) continue;
    (entries[key] ??= []).push(value.join('\n'));
  }
  return entries;
}

async function hooksOf(folders: string[]): Promise<Snapshot['hooks']> {
  const found: Snapshot['hooks'] = {};
  for (const folder of new Set(folders.map((path) => resolve(path)))) {
    const entries = await readdir(folder, { recursive: true, withFileTypes: true }).catch((error: NodeJS.ErrnoException) => {
      if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return [];
      throw error;
    });
    for (const entry of entries.filter((e) => !e.isDirectory())) {
      const path = join(entry.parentPath, entry.name);
      found[path] = await readFile(path).then((bytes) => createHash('sha256').update(bytes).digest('hex'), () => null);
    }
  }
  return found;
}

/** What the guard watches in `repo`, now. `phase` and `defaults` are full names of refs. */
export async function snapshot(repo: string, phase: string, defaults: string[]): Promise<Snapshot> {
  const { git: common } = await apexFolder(repo);
  const refs: Record<string, string> = { [phase]: await shaOf(repo, phase) };
  for (const ref of defaults) {
    const sha = await shaOf(repo, ref);
    if (sha) refs[ref] = sha;
  }
  const hooksPath = await gitOut(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks');
  const hooks = await hooksOf([join(common, 'hooks'), ...(hooksPath ? [hooksPath] : [])]);
  return { config: await configOf(repo, common), hooksPath, hooks, phase, refs };
}

/**
 * Whether `key` is a tracking line that is no worker's doing, on a branch other than the phase and default ones: one that
 * `git push -u` sets or edits, to a remote there was already, or one gone because its branch was deleted.
 */
async function tracking(repo: string, key: string, snap: Snapshot, now: Snapshot['config']): Promise<boolean> {
  const match = /^branch\.(.+)\.(remote|merge)$/.exec(key);
  const [, name, leaf] = match ?? [];
  if (!name || `refs/heads/${name}` in snap.refs) return false;
  if (!(key in now)) return !(await shaOf(repo, `refs/heads/${name}`));
  if (leaf === 'merge') return true;
  const value = now[key]!;
  return value.length === 1 && `remote.${value[0]}.url` in snap.config;
}

/** One line for each change since `snap`; none when nothing that a worker may not touch has changed. */
export async function compare(repo: string, snap: Snapshot): Promise<string[]> {
  const now = await snapshot(repo, snap.phase, Object.keys(snap.refs).filter((ref) => ref !== snap.phase));
  const changes: string[] = [];
  const keys = [...new Set([...Object.keys(snap.config), ...Object.keys(now.config)])].sort();
  for (const key of keys) {
    if (String(snap.config[key]) !== String(now.config[key]) && !(await tracking(repo, key, snap, now.config))) {
      changes.push(`git config ${key} changed`);
    }
  }
  if (snap.hooksPath !== now.hooksPath) changes.push(`the hooks path changed to ${now.hooksPath}`);
  for (const path of [...new Set([...Object.keys(snap.hooks), ...Object.keys(now.hooks)])].sort()) {
    if (snap.hooks[path] === now.hooks[path]) continue;
    changes.push(`hook file ${path} ${!(path in snap.hooks) ? 'added' : !(path in now.hooks) ? 'removed' : 'changed'}`);
  }
  for (const [ref, was] of Object.entries(snap.refs)) {
    const is = now.refs[ref] ?? '';
    if (ref === snap.phase) {
      if (is !== was) changes.push(`the phase ref ${ref} moved from ${was.slice(0, 8)} to ${is.slice(0, 8)}`);
    } else if (!is) changes.push(`the default ref ${ref} was deleted (it was ${was.slice(0, 8)})`);
    // the installed checkout moves the default branch forward by itself
    else if (is !== was && (await git(repo, 'merge-base', '--is-ancestor', was, is)).code !== 0) {
      changes.push(`the default ref ${ref} was rewritten from ${was.slice(0, 8)} to ${is.slice(0, 8)}, not a fast-forward`);
    }
  }
  return changes;
}

/**
 * What a reading seat left in its worktree: a HEAD that moved from `head`, and each tracked path that `git status` shows, a
 * difference of mode alone not counted. With `untracked` the files git does not track too, before the folder is deleted.
 */
export async function stray(worktree: string, head: string, untracked = false): Promise<string[]> {
  const found: string[] = [];
  const here = await gitOut(worktree, 'rev-parse', 'HEAD');
  if (here !== head) found.push(`HEAD moved from ${head.slice(0, 8)} to ${here.slice(0, 8)}`);
  // core.filemode=false: a checkout without an exec bit (Windows) shows every executable file as changed
  const ran = await git(worktree, '-c', 'core.filemode=false', 'status', '--porcelain', untracked ? '-uall' : '-uno', '--no-renames', '-z');
  if (ran.code !== 0) return [...found, `git status failed: ${ran.stderr.trim().slice(0, 120)}`];
  return [...found, ...ran.stdout.split('\0').filter((item) => item.length > 3).map((item) => item.slice(3))];
}
