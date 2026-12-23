// How the worker starts `apex` and `gh`. apex is this plugin's own checkout's `bin/apex` run by Python, since `apex` on a Windows PATH is
// `apex.cmd`, which Node's execFile cannot start without a shell; a plugin loaded from elsewhere falls back to `apex` on PATH (POSIX).
import { execFile, spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export type Result = { code: number; stdout: string; stderr: string }
export type Runner = (cwd: string, tool: 'apex' | 'gh', args: string[], timeoutMs: number) => Promise<Result>

/** The program and its leading arguments that start apex: `bin/apex` beside the plugin folder through `python` (Windows: the first of
 *  `python`, `py -3` that runs), else `apex` on PATH. `pythonOk` says whether a Python command runs. */
export function apexCommand(pluginDir: string | null, platform: string, exists: (p: string) => boolean,
  pythonOk: (cmd: string[]) => boolean): string[] {
  const script = pluginDir ? join(pluginDir, '..', 'bin', 'apex') : null
  if (script && exists(script)) {
    const pythons = platform === 'win32' ? [['python'], ['py', '-3']] : [['python3'], ['python']]
    const py = pythons.find(pythonOk)
    if (py) return [...py, script]
  }
  return ['apex']
}

function pluginDir(): string | null {
  try {
    return dirname(dirname(fileURLToPath(import.meta.url)))
  } catch {
    return null
  }
}

function exec(file: string, args: string[], cwd: string, timeoutMs: number): Promise<Result> {
  return new Promise((resolve) => {
    execFile(file, args, { cwd, timeout: timeoutMs, windowsHide: true, maxBuffer: 8 * 1024 * 1024, encoding: 'utf8',
      env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, stdout, stderr) => {
      const code = err ? (typeof (err as { code?: unknown }).code === 'number' ? (err as { code: number }).code : -1) : 0
      resolve({ code, stdout: String(stdout ?? ''), stderr: String(stderr ?? (err ? err.message : '')) })
    })
  })
}

function runs(cmd: string[]): boolean {
  try {
    return spawnSync(cmd[0], [...cmd.slice(1), '-c', ''], { windowsHide: true, timeout: 5000 }).status === 0
  } catch {
    return false
  }
}

let apexCmd: string[] | null = null

/** The runner the worker uses outside tests. */
export const runTool: Runner = (cwd, tool, args, timeoutMs) => {
  if (tool === 'gh') return exec('gh', args, cwd, timeoutMs)
  apexCmd ??= apexCommand(pluginDir(), process.platform, existsSync, runs)
  return exec(apexCmd[0], [...apexCmd.slice(1), ...args], cwd, timeoutMs)
}

/** Orca's own CLI shows the panel in the right sidebar without taking focus. It sits in the resources of the Orca this worker runs in,
 *  beside its executable (the worker's PATH has none): `orca.exe` on Windows, `orca` elsewhere. */
export function openPanel(): Promise<Result> {
  const bin = join(dirname(process.execPath), 'resources', 'bin')
  const cli = [join(bin, 'orca.exe'), join(bin, 'orca')].find(existsSync)
  if (!cli) return Promise.resolve({ code: -1, stdout: '', stderr: `no Orca CLI in ${bin}` })
  return exec(cli, ['plugin', 'open', 'local.apex-session', '--panel', 'session'], dirname(process.execPath), 10000)
}
