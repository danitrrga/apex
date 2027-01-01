// referent: apex lib/apex/execute/spawn.py and lib/apex/execute/orca.py (prepare_worker, _lean): a worker's worktree,
// rewritten. Differs: it is removed only when it is clean and merged; a thread's agent has no GitHub login.
import { existsSync } from 'node:fs';
import { lstat, mkdir, readdir, realpath, stat, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { apexFolder } from '../core/apex-folder.ts';
import { HostError, type Host } from '../orca/host.ts';
import { appendLine, readText, writePrivate } from '../system/files.ts';
import { git } from '../system/programs.ts';
import type { Git } from './git.ts';
import type { WorktreeRecord } from './runfiles.ts';

const SETTINGS = ['.claude', 'settings.local.json'];
const REVIEW_ROLES = ['reviewer', 'security-reviewer', 'review-verifier', 'pre-mortem', 'post-mortem'];
const REVIEW_PLUGINS = ['apex@apex', 'ponytail@ponytail'];
const UNUSED_TOOLS = ['Agent', 'AskUserQuestion', 'ListAgents', 'ReportFindings', 'ScheduleWakeup', 'ShareOnboardingGuide', 'Workflow'];

type Json = Record<string, unknown>;

async function gitOut(cwd: string, ...args: string[]): Promise<string | undefined> {
  const ran = await git(cwd, ...args);
  return ran.code === 0 ? ran.stdout.trim() : undefined;
}

export interface Wanted {
  /** where the work is, which in a phase may be apart from the main checkout */
  repoCheckout: string;
  name: string;
  base: string;
  branch: string;
  role: string;
  unit: string;
  attempt: number;
  comment: string;
  /** the workspace it goes under */
  parent?: string;
}

/**
 * A workspace at `base`, its record added to `records` before the host is asked, so that a cut or an unanswered call leaves a
 * trace. Path and branch are the ones the host answered.
 */
export async function makeWorktree(
  host: Pick<Host, 'workspaceCreate' | 'workspaceRemove'>,
  records: WorktreeRecord[],
  save: () => Promise<void>,
  wanted: Wanted,
): Promise<WorktreeRecord> {
  const { repoCheckout, name, branch, role, unit, attempt, comment, parent } = wanted;
  const base = await gitOut(repoCheckout, 'rev-parse', '--verify', '--end-of-options', `${wanted.base}^{commit}`);
  if (!base) throw new Error(`${wanted.base} is not a commit of ${repoCheckout}`);
  const record: WorktreeRecord = { path: null, branch, id: null, role, unit, attempt };
  const drop = async () => {
    records.splice(records.indexOf(record), 1);
    await save();
  };
  records.push(record);
  await save();
  let made;
  try {
    // a host knows a repository by its main folder, and the checkout of a thread is itself a worktree
    const { main } = await apexFolder(repoCheckout);
    made = await host.workspaceCreate({ repo: main, name, base, branch, ...(parent ? { parent } : {}), comment });
  } catch (error) {
    if (error instanceof HostError && error.kind === 'refused') await drop();
    throw error;
  }
  record.path = await realpath(made.path);
  record.id = made.id;
  record.branch = made.branch.replace(/^refs\/heads\//, '');
  await save();
  const head = await gitOut(record.path, 'rev-parse', 'HEAD');
  if (head === base) return record;
  // a removal that is not answered throws here, and the record stays
  await host.workspaceRemove(made.id);
  await drop();
  throw new Error(`the worktree ${record.path} was made at HEAD ${head}, not ${base}: removed`);
}

/**
 * Takes up a workspace that a cut left with its record and no path: it is looked for by its branch, so that none is made
 * twice. False when git knows none.
 */
export async function takeUpWorktree(
  git: Pick<Git, 'worktreeOf'>,
  host: Pick<Host, 'workspaceAt'>,
  repo: string,
  record: WorktreeRecord,
): Promise<boolean> {
  const path = await git.worktreeOf(repo, record.branch!);
  if (!path) return false;
  Object.assign(record, { path, id: (await host.workspaceAt(path)) ?? null });
  return true;
}

const merged = async (repo: string, commit: string) => (await git(repo, 'merge-base', '--is-ancestor', commit, 'HEAD')).code === 0;

/**
 * Removes a worktree and its branch only when nothing would be lost: it is clean, and all it has is in `repoCheckout`. A
 * path that is gone leaves only its branch. Nothing is ever forced; `notes` says what stayed and why.
 */
export async function removeWorktree(
  host: Pick<Host, 'workspaceRemove'>,
  record: WorktreeRecord,
  repoCheckout: string,
): Promise<{ removed: boolean; notes: string[] }> {
  const { path, id, branch } = record;
  if (!path || !id) return { removed: false, notes: [`no workspace is known for the branch ${branch}: one may be left over`] };
  const ref = `refs/heads/${branch}`;
  const there = () => git(repoCheckout, 'show-ref', '--verify', '--quiet', ref).then((ran) => ran.code === 0);
  if (existsSync(path)) {
    const status = await git(path, 'status', '--porcelain', '--untracked-files=all');
    if (status.code !== 0 || status.stdout.trim()) return { removed: false, notes: [`${path} kept: it is not clean`] };
    const head = await gitOut(path, 'rev-parse', 'HEAD');
    if (!head || !(await merged(repoCheckout, head)) || ((await there()) && !(await merged(repoCheckout, ref)))) {
      return { removed: false, notes: [`${path} kept: its work is not merged into ${repoCheckout}`] };
    }
    await host.workspaceRemove(id);
  }
  // the host keeps a branch that is not merged into the default branch
  if (await there()) {
    const ran = await git(repoCheckout, 'branch', '-d', branch!);
    if (ran.code !== 0) return { removed: true, notes: [`branch ${branch} kept: ${ran.stderr.trim()}`] };
  }
  return { removed: true, notes: [] };
}

export interface Prepare {
  /** where the settings are */
  mainCheckout: string;
  worktree: string;
  role: string;
  run: string;
  unit: string;
  /** an agent of a thread works without the owner's GitHub login */
  thread: boolean;
  /** the user's folder of Claude Code */
  claudeHome?: string;
}

const object = (value: unknown): value is Json => !!value && typeof value === 'object' && !Array.isArray(value);

const field = (from: Json, name: string): Json => (object(from[name]) ? from[name] : {});

/** The JSON of a file, or undefined when there is none. */
async function json(path: string): Promise<unknown> {
  try {
    return JSON.parse(await readText(path));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return undefined;
    throw new Error(`${path} cannot be read as settings: ${(error as Error).message}`);
  }
}

/** A reading role: no other plugin, no MCP server from any source, no global skill. */
async function lean(settings: Json, worktree: string, home: string): Promise<void> {
  // layered as Claude Code does: user, then project, then the local file
  const layers = [await json(join(home, 'settings.json')), await json(join(worktree, '.claude', 'settings.json')), settings];
  const plugins = Object.assign({}, ...layers.map((layer) => (object(layer) ? field(layer, 'enabledPlugins') : {}))) as Json;
  settings.enabledPlugins = Object.fromEntries(Object.entries(plugins).map(([name, on]) => [name, REVIEW_PLUGINS.includes(name) ? on : false]));
  settings.allowedMcpServers = [];
  const skills = join(home, 'skills');
  const found = await readdir(skills).catch(() => [] as string[]);
  const own = [];
  for (const name of found.sort()) {
    if (!name.startsWith('.') && (await stat(join(skills, name, 'SKILL.md')).then((s) => s.isFile(), () => false))) own.push(name);
  }
  settings.skillOverrides = Object.fromEntries([...Object.keys(field(settings, 'skillOverrides')), ...own].map((name) => [name, 'off']));
}

/** The settings that leave `gh` and `git push` without the owner's login. `empty` is a folder with nothing in it. */
function withoutLogin(empty: string): Record<string, string> {
  return {
    GH_TOKEN: 'none',
    GH_CONFIG_DIR: empty,
    GIT_TERMINAL_PROMPT: '0',
    GCM_INTERACTIVE: 'never',
    GIT_CONFIG_COUNT: '1',
    GIT_CONFIG_KEY_0: 'credential.helper',
    GIT_CONFIG_VALUE_0: '',
    // a remote over SSH asks no credential helper
    GIT_SSH_COMMAND: 'false',
  };
}

/** What a worktree holds before a session starts in it: the settings, the marker and the line that hides the settings from git. */
export async function prepareWorktree({ mainCheckout, worktree, role, run: runId, unit, thread, claudeHome }: Prepare): Promise<void> {
  const source = join(mainCheckout, ...SETTINGS);
  const settings = (await json(source)) ?? {};
  if (!object(settings) || !object(settings.env ?? {})) throw new Error(`${source}: \`env\` is not an object`);
  const rules = settings.permissions ?? {};
  const deny = object(rules) ? (rules.deny ?? []) : undefined;
  if (!object(rules) || !Array.isArray(deny)) throw new Error(`${source}: \`permissions\` is not an object with a list \`deny\``);
  settings.permissions = { ...rules, deny: [...deny, ...UNUSED_TOOLS.filter((tool) => !deny.includes(tool))] };
  settings.disableBundledSkills = true;
  if (REVIEW_ROLES.includes(role)) await lean(settings, worktree, claudeHome ?? process.env.CLAUDE_CONFIG_DIR ?? join(homedir(), '.claude'));

  const gitDir = await gitOut(worktree, 'rev-parse', '--path-format=absolute', '--absolute-git-dir');
  if (!gitDir) throw new Error(`${worktree} is not a worktree`);
  const env: Json = { ...field(settings, 'env'), FORCE_PROMPT_CACHING_5M: '1' };
  if (thread) {
    const empty = join(gitDir, 'apex-no-login');
    await mkdir(empty, { recursive: true });
    Object.assign(env, withoutLogin(empty));
  }
  settings.env = env;

  // the copy may hold secrets: never through a link that a branch or a worker put there
  for (let parts = 1; parts <= SETTINGS.length; parts++) {
    const path = join(worktree, ...SETTINGS.slice(0, parts));
    const found = await lstat(path).catch(() => undefined);
    if (found?.isSymbolicLink()) throw new Error(`${join(worktree, ...SETTINGS)} NOT written: ${path} is a link`);
  }
  const target = join(worktree, ...SETTINGS);
  await mkdir(join(worktree, SETTINGS[0]!), { recursive: true });
  await writePrivate(target, `${JSON.stringify(settings, null, 1)}\n`);
  await writeFile(join(gitDir, 'apex-worker.json'), JSON.stringify({ role, run: runId, unit }));

  // git reads the excludes of a linked worktree from the common folder only
  const info = join((await apexFolder(worktree)).git, 'info');
  await mkdir(info, { recursive: true });
  const exclude = join(info, 'exclude');
  const have = await readText(exclude).catch((error: NodeJS.ErrnoException) => {
    if (error.code === 'ENOENT') return '';
    throw error;
  });
  const line = SETTINGS.join('/');
  if (have.split(/\r?\n/).includes(line)) return;
  if (have && !have.endsWith('\n')) await appendLine(exclude, '');
  await appendLine(exclude, line);
}
