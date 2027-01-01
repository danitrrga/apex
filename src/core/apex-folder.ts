// referent: apex lib/apex/config.py (_repo, _home, apex_dir): the rules, rewritten.
import { realpathSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { basename, dirname, join, resolve } from 'node:path';
import { git } from '../system/programs.ts';

async function gitOut(cwd: string, ...args: string[]): Promise<string> {
  const ran = await git(cwd, ...args);
  return ran.code === 0 ? ran.stdout.trim() : '';
}

/** The main working tree and the common git folder of the repository `cwd` is in. */
async function repository(cwd: string): Promise<{ main: string; common: string }> {
  const answer = await gitOut(cwd, 'rev-parse', '--path-format=absolute', '--git-common-dir');
  if (!answer) throw new Error(`not in a git repository: ${cwd}`);
  const common = resolve(answer);
  const worktree = await gitOut(cwd, 'config', '--file', join(common, 'config'), '--get', 'core.worktree');
  if (worktree) return { main: resolve(common, worktree), common };
  if (basename(common) === '.git') return { main: dirname(common), common };
  throw new Error(`cannot find the main checkout: the git dir ${common} is not a .git folder and names no work tree`);
}

interface Repository {
  path: string;
  default_branch?: string;
}

interface Configuration {
  project?: { default_branch?: string; repos?: Record<string, Repository> };
}

/** The configuration of a project in `folder`, or undefined when it has none. */
async function configuration(folder: string): Promise<Configuration | undefined> {
  try {
    return JSON.parse(await readFile(join(folder, '.claude', 'apex.json'), 'utf8'));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return undefined;
    throw error;
  }
}

/** The folder of the workspace that declares the repository at `main`, when it has no configuration of its own, and its entry. */
async function workspaceOf(main: string): Promise<{ folder: string; entry: Repository } | undefined> {
  if (await configuration(main)) return undefined;
  for (let here = dirname(main); ; here = dirname(here)) {
    const found = await configuration(here);
    if (found) {
      const entry = Object.values(found.project?.repos ?? {}).find(({ path }) => {
        try {
          return realpathSync.native(join(here, path)) === realpathSync.native(main);
        } catch {
          return false; // a declared folder that is not there is not this repository
        }
      });
      return entry && { folder: here, entry };
    }
    if (dirname(here) === here) return undefined;
  }
}

/** The default branch that the configuration names for the repository at `main`. */
export async function defaultBranch(main: string): Promise<string | undefined> {
  const own = await configuration(main);
  return (own ? own.project?.default_branch : (await workspaceOf(main))?.entry.default_branch) || undefined;
}

/**
 * `apex`: the one folder where Apex keeps its runs, `apex/` in the git folder of the project, the same from every worktree and
 * every nested repository of a workspace. `git`: the common git folder of the repository `cwd` itself is in. `main`: the main
 * working tree of that repository.
 */
export async function apexFolder(cwd: string): Promise<{ apex: string; git: string; main: string }> {
  const { main, common } = await repository(cwd);
  const workspace = await workspaceOf(main);
  return { apex: join(workspace ? (await repository(workspace.folder)).common : common, 'apex'), git: common, main };
}
