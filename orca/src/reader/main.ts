// The picture on the command line, for looking and for measuring: it waits for the programs and prints JSON. It is no command of Apex.
//   node orca/src/reader/main.ts --home <main checkout>... [--also <repository>]... [--at <folder>] [--item <id>]... [--time]
import { execFile, spawnSync } from 'node:child_process'
import { existsSync, lstatSync } from 'node:fs'
import { basename, delimiter, isAbsolute, join, parse } from 'node:path'
import { parseArgs } from 'node:util'
import { apexCommand } from '../run.ts'
import type { Ask, Input, Memory } from './inside.ts'
import { read } from './read.ts'

const USAGE = 'usage: node main.ts --home <main checkout>... [--also <repository>]... [--at <folder>] [--item <id>]... [--time]\n'
const WIN = process.platform === 'win32'

// An empty or relative folder of PATH, and on Windows one without a drive, means the workspace a program runs in.
const PATH = (process.env.PATH ?? '').split(delimiter).map((d) => (WIN ? d.trim().replaceAll('"', '') : d))
  .filter((d) => isAbsolute(d) && (!WIN || parse(d).root.length > 1))

/** The full path of a program: never a bare name, which Windows looks up in the folder of the project first. */
function find(name: string): string | null {
  for (const dir of PATH) {
    const path = join(dir, WIN ? `${name}.exe` : name)
    try {
      if (!lstatSync(path).isDirectory()) return path // not stat: it cannot follow the Microsoft Store's python.exe
    } catch {
      // not in this folder
    }
  }
  return null
}

const apex = apexCommand(join(import.meta.dirname, '../..'), process.platform, existsSync, find,
  (cmd) => spawnSync(cmd[0], [...cmd.slice(1), '-c', ''], { windowsHide: true, timeout: 5000 }).status === 0)

const ask: Ask = (program, args, folder, ms) => {
  const path = program === 'apex' ? null : find(program)
  const [file, ...first] = program === 'apex' ? (apex ?? []) : path ? [path] : []
  if (!file) return Promise.resolve({ ok: false, out: '' })
  return new Promise((done) => {
    execFile(file, [...first, ...args], {
      cwd: folder, timeout: ms, windowsHide: true, maxBuffer: 32 * 1024 * 1024, encoding: 'utf8',
      env: { ...process.env, PATH: PATH.join(delimiter), NoDefaultCurrentDirectoryInExePath: '1', PYTHONIOENCODING: 'utf-8' },
    }, (error, out) => done({ ok: !error, out: String(out ?? '') }))
  })
}

function options() {
  try {
    return parseArgs({
      options: {
        home: { type: 'string', multiple: true }, also: { type: 'string', multiple: true }, at: { type: 'string' },
        item: { type: 'string', multiple: true }, time: { type: 'boolean' },
      },
    }).values
  } catch {
    return null
  }
}

const given = options()
if (!given?.home) {
  process.stderr.write(USAGE)
  process.exit(2)
}

const memory: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
const input = (wait: boolean): Input => ({
  homes: given.home!, roots: [...given.home!, ...(given.also ?? [])], at: given.at ?? null, want: given.item ?? [],
  now: Math.floor(Date.now() / 1000), memory, ask, wait,
})

let from = performance.now()
const first = await read(input(true))
if (!given.time) console.log(JSON.stringify(first.picture))
else {
  console.log(`first reading, waiting for the programs: ${((performance.now() - from) / 1000).toFixed(2)} s`)
  from = performance.now()
  const { picture } = await read(input(false))
  console.log(`second reading, with the answers at hand: ${((performance.now() - from) / 1000).toFixed(2)} s`)
  const agents = Object.values(picture.items).flatMap((i) => i.parts).flatMap((p) => p.steps).flatMap((s) => s.agents)
  console.log(`picture: ${Buffer.byteLength(JSON.stringify(picture))} bytes, ${Object.keys(picture.items).length} item(s), ${agents.length} agent(s)`)
  for (const [key, { at }] of memory.answers) {
    const [program, folder, ...args] = key.split('\n') // the one for the heals' pull requests has a name alone
    const what = folder ? `${program} ${args.join(' ').replace(/\s+/g, ' ').slice(0, 40)} (${basename(folder)})` : `gh api graphql, ${program}`
    console.log(`  ${at === null ? 'no answer' : `${picture.at - at} s old`}: ${what}`)
  }
}
