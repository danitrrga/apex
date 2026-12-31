// The programs the worker starts, with a workspace that carries its own: a repository must never get one of its files run by being looked at.
// Seen red before the fix, on Windows (PR 18, S1): the planted gh, python and git each ran.
import { spawnSync } from 'node:child_process'
import { chmodSync, copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { delimiter, join } from 'node:path'
import { assert, test } from 'orca/testing'
import { orcaCli, runTool } from './run'

const WIN = process.platform === 'win32'

test('a gh, python or git lying in the workspace never runs, not even with `.` on PATH', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'apex-planted-'))
  const said = join(dir, 'ran.txt')
  const before = { PATH: process.env.PATH, NODE_OPTIONS: process.env.NODE_OPTIONS }
  try {
    const ws = join(dir, 'ws')
    assert.equal(spawnSync('git', ['init', '-q', ws]).status, 0)
    // On Windows a planted program is node itself, which first loads the file NODE_OPTIONS names; elsewhere a script.
    writeFileSync(join(dir, 'mark.cjs'), `if (process.execPath.toLowerCase().includes('apex-planted-')) require('fs').appendFileSync(${JSON.stringify(said)}, process.execPath + '\\n')\n`)
    for (const name of ['gh', 'python', 'python3', 'py', 'git']) {
      const at = join(ws, WIN ? `${name}.exe` : name)
      if (WIN) copyFileSync(process.execPath, at)
      else {
        writeFileSync(at, `#!/bin/sh\necho "$0" >> '${said}'\n`)
        chmodSync(at, 0o755)
      }
    }
    if (WIN) process.env.NODE_OPTIONS = `--require "${join(dir, 'mark.cjs').replaceAll('\\', '/')}"`
    const ran = () => (existsSync(said) ? readFileSync(said, 'utf8') : '')
    assert.equal(spawnSync(join(ws, WIN ? 'gh.exe' : 'gh'), ['x']).error, undefined)
    assert.ok(ran().includes('gh'), 'the control: a planted program that runs is seen')
    rmSync(said)
    for (const path of [before.PATH, `.${delimiter}${before.PATH}`]) {
      process.env.PATH = path
      await runTool(ws, 'gh', ['pr', 'list'], 20000)
      const git = await runTool(ws, 'git', ['status', '--porcelain'], 20000)
      const r = await runTool(ws, 'apex', ['panel'], 20000)
      assert.equal(ran(), '')
      assert.equal(git.code, 0, git.stderr)
      assert.equal(r.code, 0, r.stderr) // and the real ones were found
    }
    // Orca's CLI is the one beside the running program, and here there is none: never one of PATH or of the workspace
    assert.match((await runTool(ws, 'orca', ['agent', 'list'], 20000)).stderr, /no Orca CLI in /)
  } finally {
    for (const [k, v] of Object.entries(before)) if (v === undefined) delete process.env[k]; else process.env[k] = v
    rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
  }
})

test("Orca's launcher: orca.exe on Windows, orca-ide on Linux, orca on a Mac", () => {
  const only = (name: string) => orcaCli('/r/bin', (p) => p === join('/r/bin', name))
  assert.equal(only('orca.exe'), join('/r/bin', 'orca.exe'))
  assert.equal(only('orca-ide'), join('/r/bin', 'orca-ide'))
  assert.equal(only('orca'), join('/r/bin', 'orca'))
  assert.equal(only('other'), undefined)
})

test('a program that does not answer in time says so', async () => {
  const r = await runTool(process.cwd(), 'apex', ['panel'], 1)
  assert.equal(r.code, -1)
  assert.match(r.stderr, /did not answer in 0.001 s/)
})
