// What fits where in the block of the phase: the row of steps, the map of the waves and the list of the agents. Only numbers go in and
// out; the sizes are those of the settled page and of phase.css. A `width` is that of the block.
export type StepState = 'waits' | 'failed' | 'live' | 'done' | 'todo'

/** The width of the block on a page: the page keeps 10 px free on each side. */
export const inBlock = (page: number): number => page - 20

/** A narrow row shows less on each step. */
export const narrow = (width: number): boolean => width < 290

/** An end of the row: how many steps are hidden there, the mark of one of them that waits or failed, and the step a click leads to. */
export type End = { more: number; mark: 'waits' | 'failed' | null; to: number }
export type Row = { first: number; shown: number; left: End | null; right: End | null }

function end(states: StepState[], from: number, to: number, next: number): End | null {
  if (to <= from) return null
  const hidden = states.slice(from, to)
  // what waits goes before what failed
  for (const mark of ['waits', 'failed'] as const) {
    const at = hidden.indexOf(mark)
    if (at >= 0) return { more: to - from, mark, to: from + at }
  }
  return { more: to - from, mark: null, to: next }
}

/** Which steps are shown: all of them, or a window of two to six that holds the open one. */
export function menu(states: StepState[], open: number, width: number): Row {
  const all = states.length
  let first = 0
  let shown = all
  if (all > 6 || (all > 4 && all * 66 + 16 > width)) {
    shown = Math.max(2, Math.min(6, Math.floor((width - 118) / 66)))
    first = Math.max(0, Math.min(all - shown, open - (shown >> 1)))
  }
  const after = first + shown
  return { first, shown, left: end(states, 0, first, first - 1), right: end(states, after, all, after) }
}

const BLOCKS = 29 // px, the height of the agents inside a step

/**
 * The blocks inside the steps: a column for each wave, `w` wide with `gap` between, and `high` for each agent, so that the height of a column
 * says how many agents its wave has. `waves` holds for each shown step the number of agents of each of its waves.
 */
export function blocks(width: number, row: Row, waves: number[][]): { w: number; gap: number; high: number } {
  const room = (width - 16 - (row.left ? 58 : 0) - (row.right ? 52 : 0)) / (row.shown + 0.25) - 2 - (narrow(width) ? 14 : 20)
  const columns = Math.max(1, ...waves.map((w) => w.length))
  const gap = columns > 7 ? 1.2 : 2.4
  const most = Math.max(4, ...waves.flat().filter((n) => n <= 8))
  return { w: Math.min(9, (room - (columns - 1) * gap) / columns), gap, high: BLOCKS / most }
}

/** How many columns the tiles of one wave take. */
export const columns = (agents: number): number => (agents > 9 ? 4 : agents > 5 ? Math.ceil(agents / 4) : 1)

export type WaveIn = { agents: number; live: boolean; todo: boolean }
export type WaveItem = { fold: 'done' | 'todo'; waves: number[] } | { wave: number; size: number }

/**
 * The map of the waves. It always fits: first the tiles shrink, then what is done folds into one tile at the left, then what comes folds
 * into one at the right. The first wave at work, else the first to come, is never folded.
 */
export function waveMap(waves: WaveIn[], width: number): { items: WaveItem[] } {
  const room = width - 38 // the map stands inside the panel of the panel
  const size = (agents: number, k: number) => (agents > 5 ? Math.min(k, 17) : k)
  let items: WaveItem[] = waves.map((_, i) => ({ wave: i, size: 0 }))
  const wide = (item: WaveItem, k: number) =>
    'fold' in item ? 30 : columns(waves[item.wave].agents) * (size(waves[item.wave].agents, k) + 3) - 3 + 10
  const need = (k: number) => items.reduce((sum, item) => sum + wide(item, k), (items.length - 1) * 11)
  const inside = (item: WaveItem) => ('fold' in item ? item.waves : [item.wave])
  let k = 24
  while (k > 18 && need(k) > room) k--
  while (need(k) > room) {
    let at = items.findIndex((i) => 'wave' in i && waves[i.wave].live)
    if (at < 0) at = items.findIndex((i) => 'wave' in i && waves[i.wave].todo)
    if (at < 0) at = items.length - 1
    const folded = 'fold' in items[0] ? 1 : 0
    const later = 'fold' in items[items.length - 1] ? items.length - 1 : items.length
    if (at - folded > 1) {
      const gone = items.slice(0, folded + 1 + (folded ? 0 : 1))
      items = [{ fold: 'done', waves: gone.flatMap(inside) }, ...items.slice(gone.length)]
    } else if (later - at > 2) {
      items = [...items.slice(0, -2), { fold: 'todo', waves: items.slice(-2).flatMap(inside) }]
    } else if (k > 14) k--
    else break
  }
  return { items: items.map((i) => ('fold' in i ? i : { wave: i.wave, size: size(waves[i.wave].agents, k) })) }
}

/** The agents of the open wave: more than five make small rows of those that go well, more than eight show six and a line for the rest. */
export const listed = (agents: number): { shown: number; small: boolean } => ({ shown: agents > 8 ? 6 : agents, small: agents > 5 })

/** A fold lists its last seven waves; this many came before them. */
export const earlier = (waves: number): number => Math.max(0, waves - 7)

/**
 * How many of the deciding tags stand beside the pill of the severity; the rest become one `+n`. `row` is the width of that row, which
 * has the label and its gap at the left and the pill and the arrow at the right.
 */
export function fits(tags: string[], level: string, row: number): number {
  const room = row - 72 - 10 - (5 * level.length + 18) - 23
  const wide = (shown: number) =>
    tags.slice(0, shown).reduce((sum, name) => sum + 6 * name.length + 14, 4 * (shown - 1)) + (shown < tags.length ? 30 : 0)
  let shown = tags.length
  while (shown > 0 && wide(shown) > room) shown--
  return shown
}
