// The pull requests of each phase and heal, from GitHub's answers: whose move an open one is, and which ones were merged.
import type { Gate, Given, Pulls, TagList } from './inside.ts'
import type { Pr, RowPr, Severity, Tag, Time } from './shape.ts'

const GATE = 'Review gate'
const GATE_TEXT = /^\S+ \[[^\]]*\]: ?(.*)$/

const CONTEXTS = `totalCount pageInfo { hasNextPage } nodes {
  __typename
  ... on CheckRun { name status conclusion startedAt completedAt
    checkSuite { app { slug } workflowRun { databaseId event workflow { databaseId name } } } }
  ... on StatusContext { context state description createdAt }
}`

/** The query of `lib/apex/commands/pr.py`, for all open ones. Without `isRequired`, which takes the number of a single one. */
export const OPEN = `query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    pullRequests(states: OPEN, first: 50) { nodes {
      number title url isDraft isCrossRepository headRefName mergeStateStatus
      labels(first: 50) { nodes { name } }
      commits(last: 1) { nodes { commit { statusCheckRollup { contexts(first: 100) { ${CONTEXTS} } } } } }
    } }
  }
}`

/** One request for all that `missing` names: `p<n>` answers the n-th of them. */
export function named(missing: string[]): string {
  const asked = missing.map((key, n) => {
    const [, owner, name, number] = key.match(/^([^/]*)\/(.*)#(\d+)$/)!
    // as string literals: the names come from a line that a person wrote
    return `p${n}: repository(owner: ${JSON.stringify(owner)}, name: ${JSON.stringify(name)}) { pullRequest(number: ${number}) { number title url mergedAt } }`
  })
  return `query { ${asked.join(' ')} }`
}

/** One request for the gate's line at the head of each: `p<n>` answers the n-th address. */
export function gates(urls: string[]): string {
  const asked = urls.map((url, n) => {
    const [, owner, name, number] = url.match(/github\.com\/([^/]+)\/([^/]+)\/pull\/(\d+)$/)!
    return `p${n}: repository(owner: ${JSON.stringify(owner)}, name: ${JSON.stringify(name)}) { pullRequest(number: ${number}) { ` +
      `labels(first: 50) { nodes { name } } commits(last: 1) { nodes { commit { status { context(name: "${GATE}") { state description } } } } } } }`
  })
  return `query { ${asked.join(' ')} }`
}

const seconds = (text: string): Time => Math.floor(Date.parse(text) / 1000)

// `_key`, `_stamp`, `_newest`, `_verdict` and `_passed` are those of pr.py.
const key = (c: any): string => {
  if (c.__typename !== 'CheckRun') return JSON.stringify([c.context])
  const run = c.checkSuite?.workflowRun
  return JSON.stringify([c.name, run?.workflow?.databaseId ?? run?.workflow?.name, c.checkSuite?.app?.slug, run?.event])
}
const flow = (c: any): string => JSON.stringify(JSON.parse(key(c)).slice(1))
const run = (c: any): number => c.checkSuite?.workflowRun?.databaseId ?? 0
const stamp = (c: any): string =>
  c.__typename !== 'CheckRun' ? c.createdAt ?? '' : c.startedAt || c.completedAt || (c.status === 'COMPLETED' ? '' : '~')

/** The context that speaks for each check: of the newest run of its workflow, and there the one that started last. */
function newest(nodes: any[]): Map<string, any> {
  const first = new Map<string, { flow: string; run: number; start: string }>()
  for (const c of nodes) {
    const at = JSON.stringify([flow(c), run(c)])
    const start = first.get(at)?.start ?? '~'
    first.set(at, { flow: flow(c), run: run(c), start: stamp(c) < start ? stamp(c) : start })
  }
  const last = new Map<string, { run: number; start: string }>()
  for (const r of first.values()) {
    const best = last.get(r.flow)
    if (!best || r.start > best.start || (r.start === best.start && r.run > best.run)) last.set(r.flow, r)
  }
  const there = new Set(nodes.filter((c) => run(c) === last.get(flow(c))!.run).map(key))
  const seen = new Map<string, any>()
  for (const c of nodes) {
    const had = seen.get(key(c))
    if (there.has(key(c)) && (!had || stamp(c) >= stamp(had))) seen.set(key(c), c)
  }
  return seen
}

function verdict(c: any): 'passed' | 'pending' | 'failed' {
  if (c.__typename === 'CheckRun') {
    if (c.status !== 'COMPLETED') return 'pending'
    return ['SUCCESS', 'NEUTRAL', 'SKIPPED'].includes(c.conclusion) ? 'passed' : 'failed'
  }
  return c.state === 'SUCCESS' ? 'passed' : ['PENDING', 'EXPECTED'].includes(c.state) ? 'pending' : 'failed'
}

/** Whether the gate's words say that a requirement passed. An older gate cuts such a text, so it may end in `...`. */
function passed(what: string): boolean {
  if (what === 'CI alone' || what.startsWith('review record valid')) return true
  const stem = what.endsWith('...') ? what.slice(0, -3) : ''
  return ['CI alone', 'review record valid at'].some((x) => stem.length >= (x === 'CI alone' ? 2 : 8) && x.startsWith(stem))
}

/** What the gate's words and the labels make of a pull request: whether it is for the owner, and whether its review passed. */
function judged(gate: Gate) {
  const text = gate.description.split(/\s+/).join(' ').trim()
  // the gate says "owner merges" from the first minute of a critical one, so the words alone would call the owner too early
  const held = /owner merges/i.test(text) || gate.labels.some((l) => l.toLowerCase() === 'review')
  const said = text.match(GATE_TEXT)?.[1].replace(/; ?owner merges$/, '')
  const reviewed = gate.state === 'SUCCESS' || (gate.state === 'PENDING' && said !== undefined && passed(said))
  return { text, held, reviewed }
}

const LEVELS = ['low', 'medium', 'high', 'critical'] as const
// `BUILTIN` of `lib/apex/core/tags.py`: their floor holds without the file
const BUILTIN: Record<string, string> =
  { 'area:gate': 'critical', 'area:hooks': 'critical', 'area:secrets': 'critical', 'area:protected': 'critical', 'surface:ui': 'medium' }
const OWN_TEXT: Record<string, string> = { 'area:protected': 'files that every project protects', 'surface:ui': 'what a person sees' }

const rank = (level: string | undefined): number => LEVELS.indexOf(level as Severity['level'])

function tag(name: string, list: TagList): Tag {
  const said = list[name]?.description
  // up to the first stop that leaves at least twenty letters: `apex's engine` alone would only say the name again
  const short = typeof said === 'string' ? said.match(/^.{20,}?(?=[:,;([]|$)/)?.[0].trim() ?? said.trim() : ''
  return { name: name.replace(/^\w+:/, '').replaceAll('-', ' '), text: short || OWN_TEXT[name] || null }
}

/** The severity that the gate wrote, `<severity> [<tags>]: <what>`, and which of its tags have that floor. */
function severity(gate: Gate, list: TagList): Severity | null {
  const { text, held, reviewed } = judged(gate)
  const line = text.match(/^(low|medium|high|critical) \[([^\]]*)(\]?)/)
  if (!line) return null
  const level = line[1] as Severity['level']
  // a list without its end was cut in a name; today's gate writes `...` for the last ones. A `phase:` tag says no severity
  const names = line[2].split(', ').slice(0, line[3] ? undefined : -1).filter((n) => /^(area|surface):[a-z0-9-]+$/.test(n))
  const floor = (name: string) => Math.max(rank(list[name]?.floor), rank(BUILTIN[name]))
  const why = names.filter((n) => floor(n) === rank(level))
  const also = names.filter((n) => !why.includes(n) && floor(n) >= 0).sort((a, b) => floor(b) - floor(a))
  return { level, why: why.map((n) => tag(n, list)), also: also.map((n) => tag(n, list)), held, reviewed }
}

/** A merged pull request with what the gate said at its head; `gate` undefined: not known yet, so the field stays away. */
export const gated = (pr: Pr, gate: Gate | null | undefined, list: TagList): Pr =>
  gate === undefined ? pr : { ...pr, severity: gate && severity(gate, list) }

/** An open pull request as the page has it. It is the owner's by the rule of `can_merge` in `lib/apex/commands/panel.py`. */
function openPr(node: any, part: string | null, list: TagList): Pr {
  const rollup = node.commits?.nodes?.[0]?.commit?.statusCheckRollup?.contexts
  const nodes: any[] = rollup?.nodes ?? []
  const seen = newest(nodes)
  const gate = [...seen.values()].find((c) => c.context === GATE)
  // a check that only an older run has is still owed
  const gone = new Set(nodes.filter((c) => !seen.has(key(c))).map((c) => c.name ?? c.context))
  gone.delete(GATE)
  const verdicts = [...seen.values()].filter((c) => c !== gate).map(verdict)
  const checks = {
    passed: verdicts.filter((v) => v === 'passed').length,
    failed: verdicts.filter((v) => v === 'failed').length,
    total: verdicts.length + gone.size,
  }
  const whole = !(rollup?.totalCount > nodes.length || rollup?.pageInfo?.hasNextPage)

  // without a gate there are no words, and a label `review` still holds it
  const said: Gate = { state: gate?.state ?? '', description: gate?.description ?? '', labels: (node.labels?.nodes ?? []).map((l: any) => l.name) }
  const { held, reviewed } = judged(said)
  const green = whole && checks.total > 0 && checks.passed === checks.total
  const theirs = Boolean(!node.isDraft && held && reviewed && green && node.mergeStateStatus !== 'DIRTY')

  return {
    number: node.number, title: node.title, url: node.url, state: node.isDraft ? 'draft' : 'open', part,
    merged_at: null, owner_merges: theirs, since: theirs ? seconds(gate.createdAt) : null, checks: whole ? checks : null,
    severity: severity(said, list),
  }
}

const mergedPr = (p: RowPr, part: string | null): Pr =>
  ({ number: p.number, title: p.title, url: p.url, state: 'merged', part, merged_at: p.merged_at, owner_merges: false, since: null, checks: null })

const fromList = (p: any, part: string | null): Pr => mergedPr({ ...p, merged_at: seconds(p.mergedAt) }, part)

const order = (a: Pr, b: Pr) => (a.merged_at ?? Infinity) - (b.merged_at ?? Infinity) || a.number - b.number

export function pulls({ docs, whose, open, all, repos, named, tags }: Given): Pulls {
  const found = new Map<string, Map<string, Pr>>() // by item, by address: the first one stays
  const add = (item: string, pr: Pr) => {
    const list = found.get(item) ?? new Map<string, Pr>()
    found.set(item, list)
    if (!list.has(pr.url)) list.set(pr.url, pr)
  }
  const byUrl = new Map<string, any>()
  for (const [repo, list] of all) {
    for (const p of list as any[]) {
      byUrl.set(p.url.toLowerCase(), p)
      const where = p.state === 'MERGED' && !p.isCrossRepository ? whose(repo, p.headRefName, seconds(p.mergedAt)) : null
      if (where) add(where.item, fromList(p, where.part))
    }
  }

  const missing = new Set<string>()
  const unanswered = new Set<string>() // items with a named one that has not been looked up
  for (const doc of docs) {
    for (const { repo, number } of doc.prs) {
      const listed = repo === null
        ? (all.get(doc.home.main) as any[] | undefined)?.find((p) => p.number === number)
        : byUrl.get(`https://github.com/${repo}/pull/${number}`.toLowerCase())
      const key = `${repo}#${number}`
      if (listed) {
        if (listed.state === 'MERGED') add(doc.id, fromList(listed, null))
      } else if (repo !== null && named.has(key)) {
        const pr = named.get(key)
        if (pr) add(doc.id, mergedPr(pr, null))
      } else if (repo !== null) {
        missing.add(key)
        unanswered.add(doc.id)
      }
    }
  }

  // A part of any item can be built in any of the repositories, so each of them has to have answered.
  const answered = (answers: Map<string, unknown>) => repos.length > 0 && repos.every((r) => answers.has(r))
  const merged = new Map(docs.map((d) => [d.id, [...(found.get(d.id)?.values() ?? [])]]))
  const rows = new Map(docs.map((d) => [d.id, !answered(all) || unanswered.has(d.id) ? null
    : merged.get(d.id)!.sort(order).map(({ number, title, url, merged_at }) => ({ number, title, url, merged_at: merged_at! }))]))

  for (const [repo, answer] of open) {
    for (const node of (answer as any)?.data?.repository?.pullRequests?.nodes ?? []) {
      const where = node.isCrossRepository ? null : whose(repo, node.headRefName)
      if (where) add(where.item, openPr(node, where.part, tags.get(repo) ?? {}))
    }
  }
  const items = new Map(docs.map((d) => [d.id, rows.get(d.id) === null || !answered(open) ? null : [...(found.get(d.id)?.values() ?? [])].sort(order)]))

  return { rows, items, missing: [...missing] }
}
