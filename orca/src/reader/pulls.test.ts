// Seen red with the name of a branch believed in every repository: `pull requests of shop:v1/phase/01 = 2, want 1`.
// Seen red with the words of the gate alone: `critical [area:gate]: no review record; owner merges = the owner's, want not yet`.
// Seen red before the severity was read: `#7 is severity undefined, want critical, decided by gate and keystone, also docs`.
// Seen red with a green one that nobody armed: `#7 = the owner's, want not theirs`.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Doc, Given, Whose } from './inside.ts'
import * as reader from './pulls.ts'

const { named, pulls } = reader

const shop = '/r/shop'
const other = '/r/other'
const home = { id: 'shop', name: 'shop', main: shop }
const phase: Doc = {
  id: 'shop:v1/phase/01', project: 'shop', kind: 'phase', num: '01', name: 'Alpha', state: 'active', closed: null, usd: null,
  milestone: 'shop:v1', home, folder: '.apex/milestones/v1/phases/01-alpha',
  stage: 'executing', stageAt: 100, first: 50, goals: [], parts: [], dropped: [], events: [], prs: [], note: null, sessions: [],
}
const heal: Doc = { ...phase, id: 'shop:v1/heal/02', kind: 'heal', num: '02', folder: '.apex/milestones/v1/heal/02-simpler' }

/** The branch names that this toy world's runs and documents give to shop; the same name elsewhere is another project's. */
const whose: Whose = (repo, branch) =>
  repo !== shop ? null
    : branch === 'apex/v1-01-alpha' ? { item: phase.id, part: null }
    : branch === 'apex/v1-01.2-beta' ? { item: phase.id, part: '01.2' }
    : branch === 'apex/v1-heal-02' ? { item: heal.id, part: null }
    : null

type Node = Record<string, unknown>
/** GitHub's text of a time, from the reader's seconds. */
const iso = (seconds: number) => new Date(seconds * 1000).toISOString()
const AT = 5000
const MERGED = 9000
const run = (name: string, conclusion: string | null, id = 1, started = iso(1000)): Node => ({
  __typename: 'CheckRun', name, status: conclusion ? 'COMPLETED' : 'IN_PROGRESS', conclusion, startedAt: started, completedAt: null,
  checkSuite: { app: { slug: 'ci' }, workflowRun: { databaseId: id, event: 'pull_request', workflow: { databaseId: 9, name: 'CI' } } },
})
const gate = (state: string, description: string): Node =>
  ({ __typename: 'StatusContext', context: 'Review gate', state, description, createdAt: iso(AT) })
const passed = (severity: string) => `${severity} [area:x]: review record valid at abc1234; owner merges`

function open(number: number, nodes: Node[], more: Node = {}, totalCount = nodes.length): Node {
  return {
    number, title: `pr ${number}`, url: `https://github.com/example/shop/pull/${number}`, headRefName: 'apex/v1-01-alpha',
    isCrossRepository: false, isDraft: false, mergeStateStatus: 'CLEAN', labels: { nodes: [] },
    commits: { nodes: [{ commit: { statusCheckRollup: { contexts: { totalCount, pageInfo: { hasNextPage: false }, nodes } } } }] },
    ...more,
  }
}
const answer = (...nodes: Node[]) => ({ data: { repository: { pullRequests: { nodes } } } })
const listed = (number: number, more: Node = {}) => ({
  number, title: `pr ${number}`, url: `https://github.com/example/shop/pull/${number}`, headRefName: 'apex/v1-01-alpha',
  state: 'MERGED', mergedAt: iso(MERGED), isCrossRepository: false, ...more,
})

const given = (more: Partial<Given> = {}): Given =>
  ({ docs: [phase, heal], whose, open: new Map([[shop, answer()]]), all: new Map([[shop, []]]), repos: [shop], named: new Map(), tags: new Map(), ...more })
const one = (node: Node) => pulls(given({ open: new Map([[shop, answer(node)]]) })).items.get(phase.id)![0]

test('a pull request belongs to the item of its branch in its repository, and none from a fork', () => {
  const got = pulls(given({
    repos: [shop, other],
    open: new Map([
      [shop, answer(open(1, []), open(2, [], { isCrossRepository: true }))],
      [other, answer(open(3, [], { url: 'https://github.com/example/other/pull/3' }))],
    ]),
    all: new Map([[shop, []], [other, []]]),
  }))
  const list = got.items.get(phase.id)!
  assert.equal(list.length, 1, `pull requests of ${phase.id} = ${list.length}, want 1`)
  assert.equal(list[0].number, 1)
})

test('it is the owner\'s only when the gate holds it for the owner, the review has passed and all is green', () => {
  const green = run('tests', 'SUCCESS')
  const held = (description: string, state = 'PENDING') => [green, gate(state, description)]
  const review = { labels: { nodes: [{ name: 'Review' }] } }
  const rows: [string, Node, boolean][] = [
    ['critical [area:gate]: no review record; owner merges', open(7, held('critical [area:gate]: no review record; owner merges')), false],
    [passed('critical'), open(7, held(passed('critical'))), true],
    ['CI alone, held', open(7, held('low [area:docs]: CI alone; owner merges')), true],
    ['a text that was cut', open(7, held('high [area:x]: review reco...'), review), true],
    ['a label and a success', open(7, held('high [area:x]: review record valid at abc1234', 'SUCCESS'), review), true],
    ['#7', open(7, held('high [area:x]: review record valid at abc1234', 'SUCCESS')), false],
    ['no gate', open(7, [green], review), false],
    ['a failed gate', open(7, held(passed('critical'), 'FAILURE')), false],
    ['a draft', open(7, held(passed('critical')), { isDraft: true }), false],
    ['a conflict', open(7, held(passed('critical')), { mergeStateStatus: 'DIRTY' }), false],
    ['no check but the gate', open(7, [gate('PENDING', passed('critical'))]), false],
    ['a red check', open(7, [run('tests', 'FAILURE'), gate('PENDING', passed('critical'))]), false],
    ['a running check', open(7, [run('tests', null), gate('PENDING', passed('critical'))]), false],
    ['checks that were not all read', open(7, held(passed('critical')), {}, 101), false],
  ]
  for (const [name, node, theirs] of rows) {
    const got = one(node)
    const [is, want] = [got.owner_merges ? "the owner's" : 'not theirs', theirs ? "the owner's" : name.startsWith('critical') ? 'not yet' : 'not theirs']
    assert.equal(got.owner_merges, theirs, `${name} = ${is}, want ${want}`)
    assert.equal(got.since, theirs ? AT : null, `${name}: since ${got.since}`)
  }
})

test('of each check the newest run counts, the gate does not, and more than 100 are not counted', () => {
  const again = [
    run('tests', 'FAILURE', 1, iso(1000)), run('lint', 'SKIPPED', 1), gate('SUCCESS', 'low [x]: CI alone'),
    run('tests', 'SUCCESS', 2, iso(2000)), run('lint', 'SUCCESS', 2, iso(2000)),
  ]
  assert.deepEqual(one(open(1, again)).checks, { passed: 2, failed: 0, total: 2 })
  const mixed = [run('tests', 'FAILURE'), run('lint', null), run('build', 'SUCCESS')]
  assert.deepEqual(one(open(1, mixed)).checks, { passed: 1, failed: 1, total: 3 })
  // a name that the newest run of its workflow does not have yet is still owed, never green
  const late = [run('tests', 'SUCCESS', 1), run('lint', 'SUCCESS', 1), run('tests', 'SUCCESS', 2, iso(2000))]
  assert.deepEqual(one(open(1, late)).checks, { passed: 1, failed: 0, total: 2 })
  assert.equal(one(open(1, [run('tests', 'SUCCESS')], {}, 101)).checks, null)
})

test('open, draft and merged ones, each once, with the part of the branch', () => {
  const got = pulls(given({
    open: new Map([[shop, answer(open(5, [], { isDraft: true, headRefName: 'apex/v1-01.2-beta' }), open(4, []))]]),
    all: new Map([[shop, [listed(4), listed(3, { isCrossRepository: true }), listed(2, { state: 'CLOSED', mergedAt: null }),
      listed(5, { state: 'OPEN', mergedAt: null })]]]),
  }))
  assert.deepEqual(got.items.get(phase.id)!.map((p) => [p.number, p.state, p.part, p.merged_at]), [
    [4, 'merged', null, MERGED], [5, 'draft', '01.2', null],
  ])
  assert.deepEqual(got.rows.get(phase.id), [{ number: 4, title: 'pr 4', url: 'https://github.com/example/shop/pull/4', merged_at: MERGED }])
})

test('a heal has also the ones its line names, here and elsewhere', () => {
  const line: Doc = { ...heal, prs: [{ repo: null, number: 8 }, { repo: null, number: 9 }, { repo: 'Example/Other', number: 71 }] }
  const all = new Map([[shop, [
    listed(8, { headRefName: 'apex/v1-heal-02' }), listed(9, { headRefName: 'fix-typo' }),
  ]]])
  const before = pulls(given({ docs: [line], all }))
  assert.deepEqual(before.missing, ['Example/Other#71'])
  assert.equal(before.rows.get(line.id), null)
  assert.equal(before.items.get(line.id), null)

  const far = { number: 71, title: 'far', url: 'https://github.com/example/other/pull/71', merged_at: MERGED - 60 }
  const after = pulls(given({ docs: [line], all, named: new Map([['Example/Other#71', far]]) }))
  assert.deepEqual(after.missing, [])
  assert.deepEqual(after.rows.get(line.id)!.map((p) => p.number), [71, 8, 9])
  assert.deepEqual(after.items.get(line.id)!.map((p) => p.number), [71, 8, 9])

  const none = pulls(given({ docs: [line], all, named: new Map([['Example/Other#71', null]]) }))
  assert.deepEqual(none.rows.get(line.id)!.map((p) => p.number), [8, 9])
  // one that a list of an asked repository has is found there, by its address
  const listedThere = pulls(given({
    docs: [line], repos: [shop, other], open: new Map([[shop, answer()], [other, answer()]]),
    all: new Map([...all, [other, [listed(71, { url: far.url })]]]),
  }))
  assert.deepEqual(listedThere.missing, [])
  assert.equal(listedThere.rows.get(line.id)!.length, 3)
})

test('nothing is known while an answer is missing', () => {
  for (const more of [{ all: new Map() }, { repos: [shop, other] }, { repos: [] }]) {
    const got = pulls(given(more))
    assert.equal(got.items.get(phase.id), null)
    assert.equal(got.rows.get(phase.id), null)
  }
  const noOpen = pulls(given({ open: new Map(), all: new Map([[shop, [listed(4)]]]) }))
  assert.equal(noOpen.items.get(phase.id), null)
  assert.equal(noOpen.rows.get(phase.id)!.length, 1)
  assert.deepEqual(pulls(given()).items.get(phase.id), [])
})

test('a name cannot break out of the request for the named ones', () => {
  const text = named(['example/other#71', 'ex"ample/o#2'])
  assert.match(text, /p0: repository\(owner: "example", name: "other"\) \{ pullRequest\(number: 71\)/)
  assert.match(text, /p1: repository\(owner: "ex\\"ample", name: "o"\)/)
})

const TAGS = {
  'area:gate': { floor: 'critical', description: 'what decides whether a change may merge: CI, the review gate' },
  'area:keystone': { floor: 'critical', description: 'imported by most of it (all of it)' },
  'area:agent-config': { floor: 'medium', description: 'what steers the agents; their settings' },
  'area:docs': { floor: 'low', description: 'prose and pictures, reversible' },
  'area:core': { floor: 'high' },
}
const severe = (description: string, state = 'PENDING', more: Node = {}) =>
  pulls(given({ open: new Map([[shop, answer(open(7, [gate(state, description)], more))]]), tags: new Map([[shop, TAGS]]) }))
    .items.get(phase.id)![0].severity
const namesOf = (tags: { name: string }[] | undefined) => (tags ?? []).map((t) => t.name)

test('the severity, the deciding tags and the others, from the line of the gate and the list of tags', () => {
  const got = severe('critical [area:docs, area:gate, area:keystone, phase:v1-01]: review record valid at abc1234; owner merges')
  assert.equal(got?.level, 'critical', `#7 is severity ${got?.level}, want critical, decided by gate and keystone, also docs`)
  assert.deepEqual(got, {
    level: 'critical',
    why: [{ name: 'gate', text: 'what decides whether a change may merge' }, { name: 'keystone', text: 'imported by most of it' }],
    also: [{ name: 'docs', text: 'prose and pictures, reversible' }],
    held: true, reviewed: true,
  })
})

test('the others go by their floor, and the tags of Apex have theirs without the list', () => {
  const got = severe('critical [area:agent-config, area:core, area:docs, area:hooks, area:protected, area:secrets, surface:ui]: no review record')
  assert.deepEqual(namesOf(got?.why), ['hooks', 'protected', 'secrets'])
  assert.deepEqual(namesOf(got?.also), ['core', 'agent config', 'ui', 'docs'])
  assert.deepEqual(got?.why.map((t) => t.text), [null, 'files that every project protects', null])
  assert.equal(got?.also[2].text, 'what a person sees')
  assert.deepEqual([got?.held, got?.reviewed], [false, false])
  // a label raised it: no tag has that floor
  assert.deepEqual(severe('high [area:docs]: CI alone')?.why, [])
  assert.equal(severe('medium [area:docs]: no review record', 'PENDING', { labels: { nodes: [{ name: 'review' }] } })?.held, true)
})

test('of a list that was cut, the names that are whole are taken', () => {
  const old = severe('critical [area:gate, area:keystone, area:do...')
  assert.deepEqual([old?.level, namesOf(old?.why), namesOf(old?.also)], ['critical', ['gate', 'keystone'], []])
  const today = severe('critical [area:gate, area:docs, ...]: review record...; owner merges')
  assert.deepEqual([namesOf(today?.why), namesOf(today?.also)], [['gate'], ['docs']])
})

test('where the gate said nothing there is no severity', () => {
  assert.equal(one(open(7, [])).severity, null)
  assert.equal(severe('waiting for CI'), null)
})

test('a merged one has what the gate said at its head, and none before that is known', () => {
  const pr = pulls(given({ all: new Map([[shop, [listed(4)]]]) })).items.get(phase.id)![0]
  assert.equal(reader.gated(pr, undefined, TAGS).severity, undefined)
  assert.equal(reader.gated(pr, null, TAGS).severity, null)
  const line = { state: 'SUCCESS', description: 'critical [area:gate]: review record valid at abc1234', labels: [] }
  const got = reader.gated(pr, line, TAGS).severity
  assert.deepEqual([got?.level, namesOf(got?.why), got?.reviewed], ['critical', ['gate'], true])
})

// Seen red with a tag of unknown floor listed as one that did not decide: `actual: [ [], [ 'core', 'docs' ] ]`.
test('without a list of tags, a tag of unknown floor is not said to have decided nothing', () => {
  const pr = pulls(given({ all: new Map([[shop, [listed(4)]]]) })).items.get(phase.id)![0]
  const line = { state: 'SUCCESS', description: 'high [area:core, area:docs, surface:ui]: review record valid at abc1234', labels: [] }
  const got = reader.gated(pr, line, {}).severity
  assert.deepEqual([namesOf(got?.why), namesOf(got?.also)], [[], ['ui']])
})
