// What fits where in the block of the phase, at the three widths of the page and in its hard cases.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { columns, fits, inBlock, menu, waveMap, type StepState, type WaveIn } from './room.ts'

const PAGES = [280, 340, 520]
const COUNTS = [1, 4, 33]
const states = (n: number, set: Record<number, StepState> = {}): StepState[] => Array.from({ length: n }, (_, i) => set[i] ?? 'todo')

/** The least a row of steps needs, from the style sheet: a step is 42 px wide in a narrow block, 78 when open, an end 30; the gap is 2. */
function needs(row: ReturnType<typeof menu>): number {
  const ends = [row.left, row.right].filter(Boolean).length
  const boxes = row.shown + ends
  return 16 + 78 + (row.shown - 1) * 42 + ends * 30 + (boxes - 1) * 2
}

test('the row of steps fits at every width, and no subphase is lost', () => {
  for (const page of PAGES) {
    for (const n of COUNTS) {
      for (const open of [0, Math.floor(n / 2), n - 1]) {
        const row = menu(states(n), open, inBlock(page))
        const at = `${n} steps at ${page} px, step ${open + 1} open`
        assert.ok(needs(row) <= inBlock(page), `${at}: the row needs ${needs(row)} px`)
        assert.ok(open >= row.first && open < row.first + row.shown, `${at}: the open step is hidden`)
        assert.equal((row.left?.more ?? 0) + row.shown + (row.right?.more ?? 0), n, at)
        if (n <= 4) assert.equal(row.shown, n, at)
      }
    }
  }
})

// Seen failing with the ends of the row left without marks: `33 steps at 280 px, step 4 waits: mark at the left end = none, want waits`
test('a hidden step that waits or failed is marked at its end, and the end leads to it', () => {
  for (const page of PAGES) {
    const row = menu(states(33, { 3: 'waits', 30: 'failed' }), 16, inBlock(page))
    const at = `33 steps at ${page} px, step 4 waits`
    assert.equal(row.left?.mark ?? 'none', 'waits', `${at}: mark at the left end = ${row.left?.mark ?? 'none'}, want waits`)
    assert.equal(row.left?.to, 3, at)
    assert.equal(row.right?.mark, 'failed', at)
    assert.equal(row.right?.to, 30, at)
  }
  // what waits goes before what failed; without either, an end leads one step on
  const both = menu(states(33, { 1: 'failed', 3: 'waits' }), 16, inBlock(280))
  assert.deepEqual([both.left?.mark, both.left?.to], ['waits', 3])
  assert.equal(both.right?.mark, null)
  assert.equal(both.right?.to, both.first + both.shown)
})

const wave = (agents: number, state: 'done' | 'live' | 'todo' = 'done'): WaveIn => ({ agents, live: state === 'live', todo: state === 'todo' })

/** The width of the drawn map: a tile of `size` px with 3 px beside it, 10 px around a wave, 11 px for the line between two, a fold 30. */
function drawn(map: ReturnType<typeof waveMap>, waves: WaveIn[]): number {
  return map.items.reduce((sum, item) => {
    if ('fold' in item) return sum + 30
    const many = waves[item.wave].agents
    return sum + columns(many) * (item.size + 3) - 3 + 10
  }, (map.items.length - 1) * 11)
}

const cases: Record<string, WaveIn[]> = {
  'one agent': [wave(1, 'live')],
  'sixteen agents': [wave(1), wave(16, 'live')],
  'five rounds of review': [wave(2), wave(2), wave(2), wave(4), wave(1), wave(3), wave(1), wave(3), wave(1), wave(3), wave(1), wave(3, 'live'), wave(1, 'todo')],
  'nine waves to come': [wave(1, 'live'), ...Array.from({ length: 8 }, () => wave(3, 'todo'))],
}

test('the map of the waves fits at every width, holds every wave once and never folds the one at work', () => {
  for (const [name, waves] of Object.entries(cases)) {
    for (const page of PAGES) {
      const map = waveMap(waves, inBlock(page))
      const at = `${name} at ${page} px`
      // the map stands 38 px inside the block
      assert.ok(drawn(map, waves) <= inBlock(page) - 38, `${at}: the map needs ${drawn(map, waves)} px`)
      assert.deepEqual(map.items.flatMap((i) => ('fold' in i ? i.waves : [i.wave])), waves.map((_, i) => i), at)
      const live = waves.findIndex((w) => w.live)
      assert.ok(map.items.some((i) => 'wave' in i && i.wave === live), `${at}: the wave at work is folded`)
      for (const item of map.items) if ('fold' in item && item.fold === 'done') assert.ok(item.waves.every((w) => !waves[w].todo), at)
    }
  }
})

// seen failing with all of them drawn: `gate, hooks, protected = 3 shown, want 2 and +1`
test('the tags beside the pill: two short ones at 360 px, one of the longest, and the rest as a number', () => {
  // the row of the severity is 28 px narrower than its block
  const row = (page: number) => inBlock(page) - 28
  const cases: [string[], number][] = [
    [['gate', 'hooks', 'protected'], 2],
    [['gate', 'keystone'], 2],
    [['agent config', 'apex engine', 'protected'], 1],
    [['gate'], 1],
    [[], 0],
  ]
  for (const [names, want] of cases) {
    const got = fits(names, 'critical', row(360))
    const rest = names.length - want
    assert.equal(got, want, `${names.join(', ')} = ${got} shown, want ${want}${rest ? ` and +${rest}` : ''}`)
  }
  assert.equal(fits(['gate', 'hooks', 'protected'], 'critical', row(520)), 3)
  assert.equal(fits(['gate', 'hooks', 'protected'], 'critical', row(280)), 1)
})
