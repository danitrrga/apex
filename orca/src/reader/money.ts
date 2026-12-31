// What Claude's work cost and when it showed signs of life, from the transcripts of Claude Code. The rules of what counts as a call,
// its tokens and its price are those of `lib/apex/execute/cost.py`. Only numbers, times and the word of a model leave this file.
import { closeSync, existsSync, openSync, readFileSync, readSync, readdirSync, statSync } from 'node:fs'
import { homedir } from 'node:os'
import { dirname, join } from 'node:path'
import type { Call, Memory, Money, Talk, Work } from './inside.ts'
import type { Time } from './shape.ts'

const PRICES = JSON.parse(readFileSync(join(import.meta.dirname, '../../../data/prices.json'), 'utf8')) as {
  per: number; write_5m: number; write_1h: number
  models: Record<string, Record<'input' | 'output' | 'cache_read', number>>
}
const DOTS = 48
const SESSION = /^[A-Za-z0-9_-][A-Za-z0-9._-]*$/ // a session id goes into a path

const family = (model: string) => Object.keys(PRICES.models).find((word) => model.toLowerCase().includes(word)) ?? null

function price({ model, tokens: t }: Call): number | null {
  const of = PRICES.models[family(model) ?? '']
  if (!of) return null
  const input = t.input + t.write_5m * PRICES.write_5m + t.write_1h * PRICES.write_1h
  return (input * of.input + t.output * of.output + t.cache_read * of.cache_read) / PRICES.per
}

const sum = (numbers: number[]) => numbers.reduce((a, b) => a + b, 0)

/** The sum of the calls that have a price; null when there are calls and none has one. */
function dollars(calls: Call[]): number | null {
  const priced = calls.map(price).filter((p) => p !== null)
  return calls.length && !priced.length ? null : sum(priced)
}

/** A line of a transcript as `[message id, call]`, or null when it is none. */
function call(line: string): [string | undefined, Call] | null {
  let data
  try {
    data = JSON.parse(line)
  } catch {
    return null
  }
  const message = data?.message
  const usage = message?.usage
  const at = Math.floor(Date.parse(data?.timestamp) / 1000)
  // `<synthetic>` is Claude Code's own placeholder row, no call of the API
  if (typeof usage !== 'object' || !usage || typeof message.model !== 'string' || message.model === '<synthetic>' || Number.isNaN(at)) return null
  const n = (v: unknown) => (Number.isInteger(v) ? (v as number) : 0)
  const made = usage.cache_creation ?? {}
  const split = (made.ephemeral_5m_input_tokens ?? made.ephemeral_1h_input_tokens) != null
  return [message.id, {
    at, model: message.model, side: !!data.isSidechain,
    tokens: {
      input: n(usage.input_tokens), output: n(usage.output_tokens), cache_read: n(usage.cache_read_input_tokens),
      write_5m: n(split ? made.ephemeral_5m_input_tokens : usage.cache_creation_input_tokens),
      write_1h: split ? n(made.ephemeral_1h_input_tokens) : 0,
    },
  }]
}

/**
 * The calls of one transcript, a message once at its last line. Only what was added since the last look is read, and half a line at
 * the end waits for the next one. A file that cannot be read now keeps what was read; null when it never was.
 */
function transcript(memory: Memory, path: string): Call[] | null {
  try {
    const { size } = statSync(path)
    let known = memory.transcripts.get(path)
    if (!known || size < known.read) known = { read: 0, calls: new Map() }
    if (size > known.read) {
      const added = Buffer.alloc(size - known.read)
      const file = openSync(path, 'r')
      let got: number
      try {
        got = readSync(file, added, 0, added.length, known.read)
      } finally {
        closeSync(file)
      }
      const whole = added.subarray(0, got).lastIndexOf(10) + 1
      for (let from = 0, to; from < whole; from = to + 1) {
        to = added.indexOf(10, from)
        const line = added.toString('utf8', from, to)
        const found = line.includes('"usage"') ? call(line) : null
        if (found) known.calls.set(found[0] || `at${known.read + from}`, found[1])
      }
      known.read += whole
    }
    memory.transcripts.set(path, known)
  } catch {
    // gone or locked: what was read stands
  }
  const known = memory.transcripts.get(path)
  return known ? [...known.calls.values()] : null
}

/** The `.jsonl` files of a folder, with `deep` at any depth. */
function transcripts(folder: string, deep: boolean): string[] {
  try {
    return readdirSync(folder, { recursive: deep, encoding: 'utf8' }).filter((f) => f.endsWith('.jsonl')).sort().map((f) => join(folder, f))
  } catch {
    return []
  }
}

/** The calls of every transcript of a worktree's folder, or null when it has none to read. */
function folderCalls(memory: Memory, projects: string, worktree: string): Call[] | null {
  const read = transcripts(join(projects, worktree.replace(/[^A-Za-z0-9]/g, '-')), true)
    .map((path) => transcript(memory, path)).filter((calls) => calls !== null)
  return read.length ? read.flat() : null
}

/** The chat that leads, between `from` and `to`: its own calls and those of its subagents. Null when a session cannot be read. */
function chat(memory: Memory, projects: string, talk: Talk, now: Time): { lead: Call[]; plan: Call[] } | null {
  const { from, to, sessions } = talk
  // work that was closed without ever being run here ends where it starts
  if (from === null || (to !== null && to <= from) || !sessions.length) return null
  const during = (c: Call) => c.at >= from && c.at <= (to ?? now)
  let folders: string[]
  try {
    folders = readdirSync(projects).sort()
  } catch {
    return null
  }
  const read = sessions.map((session) => {
    const folder = SESSION.test(session) ? folders.find((f) => existsSync(join(projects, f, `${session}.jsonl`))) : undefined
    if (folder === undefined) return null
    const path = join(projects, folder, `${session}.jsonl`)
    const own = transcript(memory, path)
    const subagents = transcripts(join(dirname(path), session, 'subagents'), false)
    return own && {
      lead: own.filter((c) => !c.side && during(c)),
      plan: subagents.flatMap((f) => transcript(memory, f) ?? []).filter(during),
    }
  })
  const found = read.filter((r) => r !== null)
  // with no call at all the window says nothing about the price, which is not the same as a price of 0
  if (found.length < read.length || found.every((r) => !r.lead.length && !r.plan.length)) return null
  return { lead: found.flatMap((r) => r.lead), plan: found.flatMap((r) => r.plan) }
}

/** More than 48 calls: their time in 48 equal steps, the first call of each. */
function dots(calls: Call[]): Time[] {
  const times = calls.map((c) => c.at).sort((a, b) => a - b)
  if (times.length <= DOTS) return times
  const step = (times[times.length - 1] - times[0]) / DOTS || 1
  const first = new Map<number, Time>()
  for (const at of times) {
    const n = Math.min(DOTS - 1, Math.floor((at - times[0]) / step))
    if (!first.has(n)) first.set(n, at)
  }
  return [...first.values()]
}

export function money(work: Work[], talk: Talk, now: Time, memory: Memory): Money {
  const projects = join(process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude'), 'projects')
  // Orca gives the path of a removed worktree to a later one, so a try has only the calls of its own time, and each call one payer
  const paid = new Set<Call>()
  const tries = work.map((w) => {
    const all = w.harness === 'claude' && w.worktree ? folderCalls(memory, projects, w.worktree) : null
    const calls = all && all.filter((c) => c.at >= w.from && c.at <= w.to && !paid.has(c))
    for (const c of calls ?? []) paid.add(c)
    return { ...w, calls }
  })
  /** The calls of these tries together, null when one of them could not be read. */
  const together = (some: typeof tries) => (some.some((t) => !t.calls) ? null : some.flatMap((t) => t.calls ?? []))

  const usd: Money['usd'] = {}
  const beats: Money['beats'] = {}
  for (const agent of new Set(work.map((w) => w.agent))) {
    const own = tries.filter((t) => t.agent === agent)
    const calls = together(own)
    usd[agent] = calls?.length && calls.every((c) => price(c) !== null) ? dollars(calls) : null
    // another program's try has no transcript: the dots are those of the Claude tries alone
    const claude = own.filter((t) => t.harness === 'claude')
    const heard = claude.length ? together(claude) : null
    beats[agent] = heard && dots(heard)
  }

  const led = chat(memory, projects, talk, now)
  const read: number[] = [] // the figures that rest on a transcript, which alone make the total
  const figure = (calls: Call[] | null) => {
    const got = calls && dollars(calls)
    if (got !== null) read.push(got)
    return got
  }
  const kind = (by: Work['by']) => {
    const all = tries.filter((t) => t.by === by)
    if (!all.length) return 0
    const claude = all.filter((t) => t.harness === 'claude')
    const calls = together(claude) // empty also when all are another program's, whose price is not known
    return calls?.length ? figure(calls) : null
  }
  const by = { plan: figure(led && led.plan), lead: figure(led && led.lead), build: kind('build'), review: kind('review'), fix: kind('fix') }
  const last = led?.lead.reduce<Call | null>((a, c) => (a && a.at > c.at ? a : c), null)
  return {
    cost: {
      usd: read.length ? sum(read) : null,
      by,
      unpriced: [...new Set(work.map((w) => w.harness).filter((h) => h !== 'claude'))].sort(),
    },
    model: last ? family(last.model) : null,
    usd,
    beats,
  }
}
