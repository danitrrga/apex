// The whole picture: the documents and runs as they are now, joined with what the programs last answered. A reading never waits for a
// program: it starts the ones that are due, and what they say is in the next picture.
import { existsSync } from 'node:fs'
import { documents } from './documents.ts'
import { checkout, homesOf, kept } from './inside.ts'
import type { Chat, Doc, Gate, Input, Memory, Program, Reading, Run, TagList } from './inside.ts'
import { chatOf, chats, lead, turn } from './lead.ts'
import { money } from './money.ts'
import { OPEN, gated, gates, named, pulls } from './pulls.ts'
import { findRuns, readItem } from './runs.ts'
import { SCHEMA } from './shape.ts'
import type { Event, Item, Picture, Pr, Row, RowPr, Source, Time } from './shape.ts'

type Answer = NonNullable<ReturnType<Memory['answers']['get']>>
/** What the answer is worth, or undefined when it is none. */
type Parse = (out: string, ok: boolean) => unknown
type Request = { source: Source; every: number; ms: number; program: Program; args: string[]; folder: string; parse: Parse; key?: string }

const RETRY = 30

const fold = (path: string) => (process.platform === 'win32' ? path.toLowerCase() : path)
const json = (text: string): any => {
  try {
    return JSON.parse(text)
  } catch {
    return undefined
  }
}

// Of Orca's two answers only what `chats` and `turn` keep is ever stored: the rest is the text of chats.
const chatList: Parse = (out, ok) => (ok && Array.isArray(json(out)?.result?.agents) ? chats(out) : undefined)
const lastTurn: Parse = (out, ok) => (ok && json(out)?.result ? turn(out) : undefined)
const lives: Parse = (out, ok) => {
  const runs = ok ? json(out)?.runs : undefined
  return Array.isArray(runs) ? runs.map((r: any) => [r.run, !!r.alive]) : undefined
}
const openList: Parse = (out, ok) => {
  const value = ok ? json(out) : undefined
  return value?.data?.repository ? value : undefined
}
const allList: Parse = (out, ok) => {
  const value = ok ? json(out) : undefined
  return Array.isArray(value) ? value : undefined
}
const count: Parse = (out, ok) => (ok && /^\d+\s*$/.test(out) ? Number(out) : undefined)

const ALL = ['pr', 'list', '--state', 'all', '--limit', '1000', '--json', 'number,title,url,headRefName,state,mergedAt,isCrossRepository']
const graphql = (query: string) => ['api', 'graphql', '-f', `query=${query}`]
const openNumbers = (value: any): number[] => value?.data?.repository?.pullRequests?.nodes?.map((n: any) => n.number) ?? []

/** The questions of one reading: what was started, and who of those asked did not answer. */
function questions(input: Input) {
  const { memory, now, ask } = input
  const sent: Promise<void>[] = []
  const asked: { request: Request; answer: Answer }[] = []

  /** The record of one question; it is asked again when its interval is over and it is not out. */
  function question(request: Request): Answer {
    const { every, ms, program, args, folder, parse } = request
    const key = request.key ?? [program, folder, ...args].join('\n')
    let answer = memory.answers.get(key)
    if (!answer) memory.answers.set(key, (answer = { asked: -Infinity, open: false, at: null, failed: false, value: undefined }))
    const record = answer
    asked.push({ request, answer: record })
    // a laptop that wakes has no network for a moment: what failed then is not left out for a whole interval
    if (!record.open && now - record.asked >= (record.failed ? Math.min(every, RETRY) : every)) {
      record.open = true
      record.asked = now
      sent.push(Promise.resolve().then(() => ask(program, args, folder, ms)).catch(() => ({ ok: false, out: '' })).then(({ ok, out }) => {
        const value = parse(out, ok)
        record.open = false
        record.failed = value === undefined
        if (value === undefined) return
        record.at = now
        record.value = value
      }))
    }
    return record
  }

  /** The sources that failed or are out past their limit, each with its oldest last answer. */
  function silent(): Picture['silent'] {
    const out: Picture['silent'] = {}
    for (const { request, answer } of asked) {
      if (!answer.failed && !(answer.open && now - answer.asked > request.ms / 1000)) continue
      const had = out[request.source]
      const at = had && (had.at === null || answer.at === null) ? null : Math.min(had?.at ?? Infinity, answer.at ?? Infinity)
      out[request.source] = { at: at === Infinity ? null : at }
    }
    return out
  }

  /** An answer stays good for twice its interval. */
  const good = <T>(answer: Answer, every: number): T | undefined =>
    answer.at !== null && now - answer.at <= 2 * every ? (answer.value as T) : undefined

  return { question, silent, good, sent }
}

const unique = (paths: (string | undefined)[]): string[] =>
  [...new Map(paths.flatMap((p) => (p ? [[fold(p), p] as const] : []))).values()]

const tagList = (memory: Memory, repo: string): TagList => kept(memory, `${repo}/.github/tags.json`, (text) => {
  const tags: unknown = JSON.parse(text).tags
  return (typeof tags === 'object' && tags !== null ? tags : {}) as TagList
}) ?? {}

const gitConfig = (memory: Memory, repo: string): string => kept(memory, `${checkout(repo)?.git}/config`, (text) => text) ?? ''

/** The `owner/name` of each repository on GitHub that a remote's URL or a pull request's address names. */
const slugs = (text: string): string[] =>
  [...text.matchAll(/github\.com[:/]([\w.-]+\/[\w.-]+?)(?:\.git)?\/?(?=\s|$|\/pull\/)/g)].map((m) => m[1].toLowerCase())

/** What the page shows when nothing is at work, so that it always has its head and its list; null: there is no row at all. */
function lastAtWork(docs: Doc[], runs: Run[]): string | null {
  const latest = (list: Doc[], at: (d: Doc) => Time) => list.reduce<Doc | undefined>((best, d) => (best && at(best) > at(d) ? best : d), undefined)
  const closed = docs.filter((d) => d.closed !== null)
  const open = docs.filter((d) => d.state === 'todo' || d.state === 'active')
  const run = runs.reduce<Run | undefined>((best, r) => (best && best.last > r.last ? best : r), undefined)
  const done = latest(closed, (d) => d.closed!)
  if (run && !(done && done.closed! > run.last)) return run.item
  return (done ?? latest(open, (d) => d.first ?? 0) ?? docs.at(-1))?.id ?? null
}

function picture(input: Input): { reading: Reading; sent: Promise<void>[] } {
  const { now, memory } = input
  const homes = homesOf(input.homes)
  const roots = unique([...homes.map((h) => h.main), ...input.roots.map((r) => checkout(r)?.main)])
  const { milestones, docs } = documents(homes, memory)
  const { question, silent, good, sent } = questions(input)
  const orcaFolder = homes[0]?.main ?? process.cwd()

  // Which runs live. A first look with nothing known tells which repositories have a run whose file says `active`.
  const files = findRuns(homes, roots, docs, new Map(), memory)
  const waveLists = unique(files.runs.filter((r) => r.live === null).map((r) => r.repo)).map((folder) =>
    question({ source: 'runs', every: 15, ms: 10_000, program: 'apex', args: ['wave', 'list', '--json'], folder, parse: lives }))
  const lastAlive = new Map(waveLists.flatMap((a) => (a.value as [string, boolean][] | undefined) ?? []))
  const { runs, whose } = findRuns(homes, roots, docs, new Map(waveLists.flatMap((a) => good<[string, boolean][]>(a, 15) ?? [])), memory)
  const runsOf = new Map(docs.map((d) => [d.id, [] as Run[]]))
  for (const run of runs) runsOf.get(run.item)?.push(run)

  const list = question({ source: 'orca', every: 5, ms: 5000, program: 'orca', args: ['agent', 'list', '--json'], folder: orcaFolder, parse: chatList })

  // Pull requests, of the homes and of each repository that holds a run of one of their items.
  const repos = unique([...homes.map((h) => h.main), ...runs.map((r) => r.repo)]).filter((r) => gitConfig(memory, r).includes('github.com'))
  const github = repos.map((repo) => {
    const all = question({ source: 'github', every: 600, ms: 30_000, program: 'gh', args: ALL, folder: repo, parse: allList })
    const args = [...graphql(OPEN), '-F', 'owner={owner}', '-F', 'name={repo}']
    const parse: Parse = (out, ok) => {
      const value = openList(out, ok)
      // one that is open no longer was merged or closed: the list of all is due
      const still = new Set(openNumbers(value))
      const before = memory.answers.get(['gh', repo, ...args].join('\n'))?.value
      if (value && openNumbers(before).some((n) => !still.has(n))) all.asked = -Infinity
      return value
    }
    return { repo, all, open: question({ source: 'github', every: 30, ms: 20_000, program: 'gh', args, folder: repo, parse }) }
  })

  const namedBefore = [...memory.answers.keys()].find((k) => k.startsWith('named\n'))
  const found = memory.answers.get(namedBefore ?? '')?.value as Record<string, RowPr | null> | undefined
  const tags = new Map(repos.map((repo) => [repo, tagList(memory, repo)]))
  const given = (value: (answer: Answer, every: number) => unknown) => pulls({
    docs, whose, repos, tags, named: new Map(Object.entries(found ?? {})),
    all: new Map(github.flatMap((g) => (value(g.all, 600) ? [[g.repo, value(g.all, 600)]] : []))),
    open: new Map(github.flatMap((g) => (value(g.open, 30) ? [[g.repo, value(g.open, 30)]] : []))),
  })
  const last = given((a) => a.value)
  const fresh = given(good)

  // A heal's pull requests in other repositories, asked in one request once every list of all has come back.
  const keys = [...new Set([...last.missing, ...Object.keys(found ?? {}).filter((k) => !found![k])])]
  if (keys.length && github.every((g) => g.all.at !== null || g.all.failed)) {
    // the key holds the list, so one with a new name is asked for at once; a list that only lost an answered one is not new
    const key = last.missing.length || !namedBefore ? ['named', ...keys].join('\n') : namedBefore
    const before = memory.answers.get(namedBefore ?? '')
    if (before && key !== namedBefore) {
      memory.answers.delete(namedBefore!)
      memory.answers.set(key, { ...before, asked: -Infinity, open: false, failed: false })
    }
    question({
      source: 'github', key, every: 600, ms: 20_000, program: 'gh', args: graphql(named(keys)), folder: orcaFolder,
      // GitHub fails the whole command for one that it does not know, and still answers for the others
      parse: (out) => {
        const data = json(out)?.data
        if (!data) return undefined
        const answered = keys.map((key, n) => {
          const pr = data[`p${n}`]?.pullRequest
          return [key, pr?.mergedAt ? { number: pr.number, title: pr.title, url: pr.url, merged_at: Math.floor(Date.parse(pr.mergedAt) / 1000) } : null]
        })
        return { ...found, ...Object.fromEntries(answered) }
      },
    })
  }

  const repoOf = new Map(github.flatMap((g) => ((g.all.value ?? []) as { url: string }[]).map((p) => [p.url, g.repo] as const)))

  /** The list of tags of a pull request's repository; one that is not listed is found among the roots by its remote. */
  function tagsOf(url: string): TagList {
    const repo = repoOf.get(url) ?? roots.find((r) => slugs(gitConfig(memory, r)).includes(slugs(url)[0]))
    return repo ? tags.get(repo) ?? tagList(memory, repo) : {}
  }

  /** The merged ones with their severity. One question for all of an item; their addresses are its key, and it is never due again. */
  function severe(prs: Pr[]): Pr[] {
    const urls = prs.filter((p) => p.state === 'merged' && p.url.startsWith('https://github.com/')).map((p) => p.url).sort()
    if (!urls.length) return prs
    const answer = question({
      source: 'github', key: ['gates', ...urls].join('\n'), every: Infinity, ms: 20_000, program: 'gh', args: graphql(gates(urls)),
      folder: orcaFolder,
      parse: (out) => {
        const data = json(out)?.data
        if (!data) return undefined
        return new Map(urls.map((url, n): [string, Gate | null] => {
          const pr = data[`p${n}`]?.pullRequest
          const said = pr?.commits?.nodes?.[0]?.commit?.status?.context
          return [url, said ? { ...said, labels: (pr.labels?.nodes ?? []).map((l: any) => l.name) } : null]
        }))
      },
    })
    const lines = answer.value as Map<string, Gate | null> | undefined
    return prs.map((p) => gated(p, lines?.get(p.url), tagsOf(p.url)))
  }

  // Which items are at work is decided with the last answer that came; only the values that rest on it go away.
  const listed = new Set((list.value as Chat[] | undefined)?.map((c) => c.id))
  const atWork = (d: Doc) => {
    const own = runsOf.get(d.id)!
    const open = d.state === 'todo' || d.state === 'active'
    return files.runs.some((r) => r.item === d.id && r.live === null && lastAlive.get(r.id) !== false) ||
      !!last.items.get(d.id)?.some((p) => p.owner_merges) || (open && listed.has(chatOf(d, own) ?? ''))
  }
  const active = docs.filter(atWork).map((d) => d.id)

  const here = input.at ? checkout(input.at) : null
  const hereRepo = here && (roots.find((r) => fold(r) === fold(here.main)) ?? here.main)
  const view = (here?.branch ? whose(hereRepo!, here.branch)?.item : null) ??
    (active.length === 1 ? active[0] : active.length ? null : lastAtWork(docs, runs))

  const items: Picture['items'] = {}
  const places: Reading['places'] = {}
  const chatsNow = good<Chat[]>(list, 5) ?? null
  for (const id of new Set([...active, ...(view ? [view] : []), ...input.want])) {
    const doc = docs.find((d) => d.id === id)
    if (!doc) continue
    const own = runsOf.get(id)!
    const built = readItem(doc, own, now, memory)
    const spent = money(built.work, { sessions: doc.sessions, from: doc.first, to: doc.closed }, now, memory)

    let asked: Time | null = null
    for (const agent of built.parts.flatMap((p) => p.steps).flatMap((s) => s.agents)) {
      agent.usd = spent.usd[agent.id] ?? null
      agent.beats = spent.beats[agent.id] ?? null
      // its dots are of Claude alone, so they say when it began only where Claude began it
      if (built.work.find((w) => w.agent === agent.id)?.harness === 'claude') agent.started = agent.beats?.[0] ?? agent.started
      if (agent.state === 'asking' && agent.asked !== null) asked = Math.min(asked ?? agent.asked, agent.asked)
    }

    const chat = chatOf(doc, own)
    let ended: string | null = null
    if (asked !== null && chat) {
      const args = ['agent', 'read', `orca_session_id:${chat}`, '--limit', '1', '--json']
      ended = good<string | null>(question({ source: 'orca', every: 5, ms: 5000, program: 'orca', args, folder: orcaFolder, parse: lastTurn }), 5) ?? null
    }

    // The commits of the runs' branches that are not on the default branch, in each repository that has one to compare with.
    const counts = unique(own.map((r) => r.repo)).map((folder) => {
      const branches = [...new Set(own.filter((r) => r.repo === folder && r.branch).map((r) => `refs/heads/${r.branch}`))].sort()
      if (!branches.length || !existsSync(`${checkout(folder)?.git}/refs/remotes/origin/HEAD`)) return null
      const args = ['rev-list', '--count', '--no-merges', '--ignore-missing', ...branches, '--not', 'refs/remotes/origin/HEAD']
      return good<number>(question({ source: 'git', every: 15, ms: 5000, program: 'git', args, folder, parse: count }), 15) ?? null
    })
    const commits = counts.includes(null) ? null : counts.reduce<number>((sum, n) => sum + n!, 0)

    const theirs = fresh.items.get(id)
    const prs: Pr[] | null = theirs ? severe(theirs) : null
    const merged = (prs ?? []).filter((p) => p.state === 'merged').map((p): Event =>
      ({ at: p.merged_at!, code: 'merged', number: p.number, ...(p.part === null ? {} : { part: p.part }) }))

    items[id] = {
      id, project: doc.project, kind: doc.kind, num: doc.num, name: doc.name, stage: doc.stage,
      started: doc.first ?? (own.length ? Math.min(...own.map((r) => r.started)) : null), ended: doc.closed,
      lead: lead({ doc, runs: own, asked, prs, chats: chatsNow, turn: ended, model: spent.model }),
      cost: spent.cost, goals: doc.goals.map((g) => ({ ...g, met: built.met[g.id] ?? g.met })),
      commits: commits || null, // 0 after the merge says nothing
      findings: built.findings, prs, parts: built.parts,
      events: [...doc.events, ...built.events, ...merged].sort((a, b) => b.at - a.at).slice(0, 40),
    } satisfies Item
    places[id] = { agents: built.places, lead: chatsNow?.find((c) => c.id === chat)?.worktreeId ?? null }
  }

  const row = (d: Doc): Row => {
    const nums = new Set(runsOf.get(d.id)!.map((r) => r.part))
    // where the parts have numbers, a run of the whole phase is none of them; else the phase is its one part
    if (d.parts.some((p) => p.num !== null) || [...nums].some((n) => n !== null)) nums.delete(null)
    for (const num of d.dropped) nums.delete(num)
    const { id, project, kind, num, name, state, closed, usd } = d
    return { id, project, kind, num, name, state, closed, usd, pieces: nums.size, prs: fresh.rows.get(id) ?? null }
  }

  return {
    sent,
    reading: {
      places,
      picture: {
        schema: SCHEMA, at: now, projects: homes.map(({ id, name }) => ({ id, name })), view, active,
        milestones: milestones.map((m) => ({ ...m, rows: docs.filter((d) => d.milestone === m.id).map(row) })),
        items, silent: silent(),
      },
    },
  }
}

export async function read(input: Input): Promise<Reading> {
  for (;;) {
    const { reading, sent } = picture(input)
    if (!input.wait || !sent.length) return reading
    await Promise.all(sent)
  }
}
