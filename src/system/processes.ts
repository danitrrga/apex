// referent: apex lib/apex/sysutil.py (pid_alive, _zombie): the rules, rewritten.
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { existsSync, readFileSync } from 'node:fs';
import { findProgram, programFile, type RunOptions } from './programs.ts';

/** Whether a live process has this pid. Signal 0 only asks, on Windows too. */
export function isAlive(pid: number): boolean {
  // 0 and below name process groups
  if (!Number.isInteger(pid) || pid <= 0 || pid > 0x7fffffff) return false;
  return takesSignal(pid) && (process.platform === 'win32' || !isZombie(pid));
}

function takesSignal(pid: number): boolean {
  try {
    process.kill(pid, 0);
  } catch (error) {
    const { code } = error as NodeJS.ErrnoException;
    if (code === 'ESRCH') return false;
    if (code !== 'EPERM') throw error;
  }
  return true;
}

/**
 * Whether the process signal 0 has just reached has ended: a zombie, or one reaped since. Without an answer it is not called
 * one, so nothing ends or forgets a live process. `proc` is where /proc is.
 */
export function isZombie(pid: number, proc = '/proc'): boolean {
  try {
    const stat = readFileSync(`${proc}/${pid}/stat`, 'utf8');
    return stat.slice(stat.lastIndexOf(')') + 1).trim().startsWith('Z');
  } catch (error) {
    const { code } = error as NodeJS.ErrnoException;
    // signal 0 again: a /proc mounted with hidepid lacks another user's live process too
    if ((code === 'ENOENT' || code === 'ESRCH') && existsSync(`${proc}/self`)) return !takesSignal(pid);
    // no /proc on macOS
    const ps = findProgram('ps');
    return !!ps && !!spawnSync(ps, ['-o', 'stat=', '-p', String(pid)], { encoding: 'utf8' }).stdout?.trim().startsWith('Z');
  }
}

/** Starts a program that goes on after this one ends, with nothing to read or write, and gives its pid. */
export async function startApart(program: string, args: string[], where: Pick<RunOptions, 'cwd' | 'env'> = {}): Promise<number> {
  const child = spawn(programFile(program, where.env), args, { ...where, detached: true, stdio: 'ignore', windowsHide: true });
  await once(child, 'spawn');
  child.unref();
  return child.pid!;
}
