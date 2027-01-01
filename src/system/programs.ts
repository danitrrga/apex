// referent: apex lib/apex/sysutil.py (find_program): the rules, rewritten.
import { execFile } from 'node:child_process';
import { accessSync, constants, statSync } from 'node:fs';
import { delimiter, isAbsolute, join } from 'node:path';

const WINDOWS = process.platform === 'win32';

/** One place whatever the working folder and, on Windows, the current drive: isAbsolute takes `\tools`, on whichever is current. */
function isWhole(path: string): boolean {
  return WINDOWS ? /^([a-z]:[\\/]|[\\/]{2}[^\\/])/i.test(path) : isAbsolute(path);
}

/**
 * The full path of `name` in the absolute folders of `path`. A relative or empty entry would let the working folder supply the
 * program, and on Windows a .cmd or .bat would be read again by cmd.exe, so only .exe and .com count there.
 */
export function findProgram(name: string, path = process.env.PATH ?? ''): string | undefined {
  if (/[\\/]/.test(name)) return undefined;
  for (const entry of path.split(delimiter)) {
    const dir = WINDOWS ? entry.trim().replace(/^"+|"+$/g, '') : entry;
    if (!isWhole(dir)) continue;
    for (const extension of WINDOWS ? ['.exe', '.com'] : ['']) {
      const file = join(dir, name + extension);
      try {
        if (!statSync(file).isFile()) continue;
        if (!WINDOWS) accessSync(file, constants.X_OK);
        return file;
      } catch {
        // not here, or not to be run: the next folder
      }
    }
  }
  return undefined;
}

/**
 * The first Python on `path` that runs `code` to exit 0. Windows asks `python` first: its `python3` can be the Store's stub,
 * which runs nothing.
 */
export async function findPython(code = '', path?: string): Promise<string | undefined> {
  for (const name of WINDOWS ? ['python', 'python3'] : ['python3', 'python']) {
    const file = findProgram(name, path);
    if (file && (await run(file, ['-c', code]).then((out) => out.code === 0, () => false))) return file;
  }
  return undefined;
}

/** The PATH a program given `env` would see. */
function searchPath(env: NodeJS.ProcessEnv): string | undefined {
  if (!WINDOWS) return env.PATH;
  // the name in any case; of several, Node hands a child the first in sorted order
  const key = Object.keys(env).filter((name) => name.toUpperCase() === 'PATH' && env[name] !== undefined).sort()[0];
  return key === undefined ? undefined : env[key];
}

/** A whole path as it is, a bare name through findProgram on the PATH of `env`. Anything else is not found. */
export function programFile(program: string, env = process.env): string {
  const file = isWhole(program) ? program : findProgram(program, searchPath(env) ?? '');
  if (!file) throw new Error(`program not found on PATH: ${program}`);
  return file;
}

export interface Output {
  code: number;
  stdout: string;
  stderr: string;
}

export interface RunOptions {
  cwd?: string;
  env?: NodeJS.ProcessEnv;
  input?: string;
  timeoutMs?: number;
}

export const git = (cwd: string, ...args: string[]) => run('git', ['-C', cwd, ...args]);

/** Runs a program to its end. A run cut by the time limit, a signal or the size limit is an error, never a short answer. */
export async function run(program: string, args: string[], options: RunOptions = {}): Promise<Output> {
  const { input, timeoutMs = 120_000, ...where } = options;
  const file = programFile(program, where.env);
  return new Promise((resolve, reject) => {
    let late = false;
    const child = execFile(
      file,
      args,
      { ...where, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024, windowsHide: true },
      (error, stdout, stderr) => {
        clearTimeout(timer);
        if (late) reject(new Error(`${program} did not end within ${timeoutMs} ms`));
        else if (!error) resolve({ code: 0, stdout, stderr });
        else if (typeof error.code === 'number') resolve({ code: error.code, stdout, stderr });
        else reject(error);
      },
    );
    const cut = () => {
      late = true;
      child.stdout?.destroy();
      child.stderr?.destroy();
      child.kill('SIGKILL');
    };
    // Node's timer takes 32 bits and makes anything longer 1 ms
    const timer = Number.isFinite(timeoutMs) ? setTimeout(cut, Math.min(timeoutMs, 2 ** 31 - 1)) : undefined;
    // a program that ends without reading its input is answered by its exit code
    child.stdin?.on('error', () => {});
    child.stdin?.end(input);
  });
}
