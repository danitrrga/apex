// How the worker starts `apex`, `gh`, `git` and Orca's CLI. apex is this plugin's own checkout's `bin/apex` run by Python, since `apex` on
// a Windows PATH is `apex.cmd`, which Node's execFile cannot start without a shell; a plugin loaded from elsewhere falls back to `apex` on
// PATH (POSIX).
import { execFile, spawnSync } from 'node:child_process'
import { existsSync, lstatSync } from 'node:fs'
import { delimiter, dirname, isAbsolute, join, parse } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Program } from './reader/inside.ts'

export type Result = { code: number; stdout: string; stderr: string }
export type Runner = (cwd: string, tool: Program, args: string[], timeoutMs: number) => Promise<Result>

const WIN = process.platform === 'win32'

/** The folders of PATH that are absolute: an empty or a relative one means the workspace a tool runs in. */
export function pathDirs(): string[] {
  return (process.env.PATH ?? '').split(delimiter).map((d) => (WIN ? d.trim().replaceAll('"', '') : d))
    .filter((d) => isAbsolute(d) && (!WIN || parse(d).root.length > 1)) // `\tools` has no drive: it is on the workspace's
}

/** The full path of a program, as `sysutil.find_program` finds it: never a bare name, which Windows looks up in the workspace first. */
export function findProgram(name: string): string | null {
  for (const d of pathDirs()) {
    const p = join(d, WIN ? `${name}.exe` : name)
    try {
      if (!lstatSync(p).isDirectory()) return p // not stat: it cannot follow the Microsoft Store's python.exe
    } catch {
      // not in this folder
    }
  }
  return null
}

/** The program and its leading arguments that start apex: `bin/apex` beside the plugin folder through `python` (Windows: the first of
 *  `python`, `py -3` that runs), else `apex` on PATH, or null with neither. `find` gives a program's full path; `pythonOk` says whether a
 *  Python command runs. */
export function apexCommand(pluginDir: string | null, platform: string, exists: (p: string) => boolean,
  find: (name: string) => string | null, pythonOk: (cmd: string[]) => boolean): string[] | null {
  const script = pluginDir ? join(pluginDir, '..', 'bin', 'apex') : null
  if (script && exists(script)) {
    const pythons = platform === 'win32' ? [['python'], ['py', '-3']] : [['python3'], ['python']]
    for (const [name, ...rest] of pythons) {
      const py = find(name)
      if (py && pythonOk([py, ...rest])) return [py, ...rest, script]
    }
  }
  const apex = find('apex')
  return apex ? [apex] : null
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
    execFile(file, args, { cwd, timeout: timeoutMs, windowsHide: true, maxBuffer: 32 * 1024 * 1024, encoding: 'utf8',
      // What the tool starts by a bare name (`git`) is not looked up in the workspace either, as in bin/apex.cmd.
      env: { ...process.env, PATH: pathDirs().join(delimiter), NoDefaultCurrentDirectoryInExePath: '1', PYTHONIOENCODING: 'utf-8' } }, (err, stdout, stderr) => {
      const code = err ? (typeof (err as { code?: unknown }).code === 'number' ? (err as { code: number }).code : -1) : 0
      // Node gives an empty stderr, not none, for a program that did not start or did not end in time.
      const why = code !== -1 ? '' : err?.killed ? `${file} did not answer in ${timeoutMs / 1000} s` : (err?.message ?? '')
      resolve({ code, stdout: String(stdout ?? ''), stderr: String(stderr || why) })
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

/** The runner the worker uses outside tests. Orca's CLI sits in the resources of the Orca this worker runs in, beside its executable
 *  (the worker's PATH has none). */
export const runTool: Runner = (cwd, tool, args, timeoutMs) => {
  const none = (stderr: string) => Promise.resolve({ code: -1, stdout: '', stderr })
  let cmd: string[] | null
  if (tool === 'apex') {
    cmd = apexCmd ??= apexCommand(pluginDir(), process.platform, existsSync, findProgram, runs)
    if (!cmd) return none('no Python 3 and no apex on PATH')
  } else if (tool === 'orca') {
    const bin = join(dirname(process.execPath), 'resources', 'bin')
    const cli = orcaCli(bin, existsSync)
    if (!cli) return none(`no Orca CLI in ${bin}`)
    cmd = [cli]
  } else {
    const path = findProgram(tool)
    if (!path) return none(`${tool} is not on PATH`)
    cmd = [path]
  }
  return exec(cmd[0], [...cmd.slice(1), ...args], cwd, timeoutMs)
}

/** Orca's launcher in the folder `bin`: `orca.exe` on Windows, `orca-ide` on Linux, `orca` on a Mac. */
export function orcaCli(bin: string, exists: (p: string) => boolean): string | undefined {
  return ['orca.exe', 'orca-ide', 'orca'].map((x) => join(bin, x)).find(exists)
}

/** Shows the panel in the right sidebar without taking focus. */
export function openPanel(): Promise<Result> {
  return runTool(dirname(process.execPath), 'orca', ['plugin', 'open', 'local.apex-session', '--panel', 'session'], 10000)
}
