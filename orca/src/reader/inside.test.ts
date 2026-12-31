// Seen red with only the new prefix read: `fwx/v1-01-alpha = nothing, want shop:v1/phase/01`.
// Seen red with the number of the piece passed over: `apex/v1-heal-07-33-x = part none, want 33`.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, unlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, parse } from 'node:path'
import { after, test } from 'node:test'
import { agentId, checkout, fromBranch, fromFolder, homesOf, kept } from './inside.ts'
import type { Home, Memory, Where } from './inside.ts'

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-inside-')))
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))
const slashed = (path: string) => path.replaceAll('\\', '/')

const home: Home = { id: 'shop', name: 'shop', main: '/r/shop' }
const where = (item: string, part: string | null = null): Where => ({ item: `shop:${item}`, part })

/** One row each: what was read, and the item and part a person would name. */
function table(read: (home: Home, text: string) => Where | null, rows: [string, Where | null][]) {
  for (const [text, want] of rows) {
    const got = read(home, text)
    assert.equal(got?.item ?? 'nothing', want?.item ?? 'nothing', `${text} = ${got?.item ?? 'nothing'}, want ${want?.item ?? 'nothing'}`)
    assert.equal(got?.part ?? 'none', want?.part ?? 'none', `${text} = part ${got?.part ?? 'none'}, want ${want?.part ?? 'none'}`)
  }
}

test('which phase or heal, and which part of it, a folder is', () => {
  const phases = '.apex/milestones/v1/phases'
  table(fromFolder, [
    [`${phases}/07-checkout`, where('v1/phase/07')],
    [`${phases}/07-checkout/`, where('v1/phase/07')],
    [`${phases}/07-checkout/plan.md`, where('v1/phase/07')],
    [`${phases}/07-checkout/research/cost.json`, where('v1/phase/07')],
    [`${phases}/07-checkout/07.2-payment`, where('v1/phase/07', '07.2')],
    [`${phases}/07-checkout/07.2-payment/research/cost.json`, where('v1/phase/07', '07.2')],
    ['.apex\\milestones\\v1.102\\phases\\07-checkout\\07.2-payment', where('v1.102/phase/07', '07.2')],
    ['.apex/milestones/v2/heal/07-simpler', where('v2/heal/07')],
    ['.apex/milestones/v2/heal/07-simpler/33-search/plan.md', where('v2/heal/07', '33')],
    ['.apex/subprojects/web/milestones/v2/phases/03-cart', where('web/v2/phase/03')],
    ['.apex/milestones/v1', null],
    ['.apex/milestones/v1/milestone.md', null],
    ['.apex/project.md', null],
    ['src/milestones/v1/phases/07-checkout', null],
  ])
})

test('which phase or heal, and which part of it, a branch is, also under the old name', () => {
  table(fromBranch, [
    ['apex/v1-01-alpha', where('v1/phase/01')],
    ['fwx/v1-01-alpha', where('v1/phase/01')],
    ['apex/v1-07', where('v1/phase/07')],
    ['apex/v1-07.2-payment', where('v1/phase/07', '07.2')],
    ['apex/v1-07.2', where('v1/phase/07', '07.2')],
    ['apex/web/v2-03-cart', where('web/v2/phase/03')],
    ['apex/v1.102-heal-07', where('v1.102/heal/07')],
    ['apex/v1-heal-07-simpler', where('v1/heal/07')],
    ['apex/v1-heal-07-33-x', where('v1/heal/07', '33')],
    ['fwx/v1-heal-07-33', where('v1/heal/07', '33')],
    ['apex/v1-heal-07.33-x', where('v1/heal/07')],
    ['apex-wt/02.2-reader-0cf5288-1-T1', null],
    ['apex/v1-07x', null],
    ['apex/v1-alpha', null],
    ['feature/v1-01-alpha', null],
    ['master', null],
  ])
})

test('the id of an agent names its run only when it is not a task', () => {
  assert.equal(agentId('07.1', 'T3'), '07.1/T3')
  assert.equal(agentId('07.1', 'r1-sec', 'run-a'), '07.1/run-a/r1-sec')
})

const git = (folder: string, ...args: string[]) => execFileSync('git', ['-C', folder, '-c', 'user.name=n', '-c', 'user.email=n@example.com', ...args], {
  env: { ...process.env, GIT_CONFIG_GLOBAL: join(top, 'no-config'), GIT_CONFIG_NOSYSTEM: '1' },
})

/** A repository under `top` on the branch `main`, with a project name when one is given and `.apex/milestones` unless left out. */
function project(at: string, name: string | null, documents = true) {
  const main = join(top, at)
  mkdirSync(main, { recursive: true })
  git(main, 'init', '-q', '-b', 'main')
  git(main, 'commit', '-q', '--allow-empty', '-m', 'first')
  if (documents) mkdirSync(join(main, '.apex', 'milestones'), { recursive: true })
  if (name) {
    mkdirSync(join(main, '.claude'))
    writeFileSync(join(main, '.claude', 'apex.json'), JSON.stringify({ project: { name } }))
  }
  return main
}

test('the main checkout, the git folder and the branch of a folder, without a program', () => {
  const main = project('one/shop', null)
  const linked = join(top, 'one', 'linked')
  git(main, 'worktree', 'add', '-q', '-b', 'apex/v1-01-alpha', linked)
  mkdirSync(join(linked, 'deep', 'er'), { recursive: true })
  const want = { main: slashed(main), git: slashed(join(main, '.git')) }
  assert.deepEqual(checkout(main), { ...want, branch: 'main' })
  assert.deepEqual(checkout(slashed(main)), checkout(main), 'one repository, however it is written')
  assert.deepEqual(checkout(join(linked, 'deep', 'er')), { ...want, branch: 'apex/v1-01-alpha' })
  git(linked, 'checkout', '-q', '--detach')
  assert.deepEqual(checkout(linked), { ...want, branch: null })
  // the root of the disk, since the temporary folder may itself lie in a repository
  assert.equal(checkout(parse(top).root), null)
})

test('the projects of the folders, each id once', () => {
  const a = project('two/a/shop', null)
  const b = project('two/b/other', 'shop')
  const bare = project('two/c/bare', null, false)
  const got = homesOf([a, slashed(a), bare, b, join(top, 'two')])
  assert.deepEqual(got, [
    { id: 'shop', name: 'shop', main: slashed(a) },
    { id: 'shop-2', name: 'shop', main: slashed(b) },
  ])
})

test('a file is read again only when it changed, and keeps its last value while it cannot be read', () => {
  const memory: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
  const path = join(top, 'state.json')
  let reads = 0
  const read = () => kept(memory, path, (text) => (reads++, JSON.parse(text) as { n: number }))

  assert.equal(read(), null)
  writeFileSync(path, '{"n":1}')
  assert.deepEqual(read(), { n: 1 })
  assert.deepEqual(read(), { n: 1 })
  assert.equal(reads, 1, 'an unchanged file is parsed once')

  writeFileSync(path, '{"n":22')
  assert.deepEqual(read(), { n: 1 }, 'a half written file keeps the last value')
  writeFileSync(path, '{"n":333}')
  assert.deepEqual(read(), { n: 333 })

  unlinkSync(path)
  mkdirSync(path)
  assert.deepEqual(read(), { n: 333 }, 'a path that cannot be read keeps the last value')
  rmSync(path, { recursive: true })
  assert.equal(read(), null, 'a file that is gone is null')
})
