// Seen red with the number of the shape not looked at: `a picture with schema 2 = drawn, want newer`.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { accept } from './shape.ts'

const sample = () => JSON.parse(readFileSync(join(import.meta.dirname, 'sample.json'), 'utf8'))
const said = (value: unknown) => {
  const got = accept(value)
  return typeof got === 'string' ? got : 'drawn'
}

test('a picture of a newer Apex is refused with a word of its own', () => {
  const newer = said({ ...sample(), schema: 2 })
  assert.equal(newer, 'newer', `a picture with schema 2 = ${newer}, want newer`)
  // whatever else a newer shape holds, the number alone says it
  assert.equal(said({ schema: 3 }), 'newer')
})

test('what is no picture is unreadable', () => {
  const { items: _, ...half } = sample()
  for (const value of [null, 'text', [], {}, half, { ...sample(), schema: '1' }, { ...sample(), schema: 0 }, { ...sample(), at: null }]) {
    assert.equal(said(value), 'unreadable', `${JSON.stringify(value)?.slice(0, 60)}`)
  }
})

// The page is built against the sample, so every object in it holds every field of the shape: none is left for the page to guess.
test('the sample is a whole picture', () => {
  const picture = accept(sample())
  assert.ok(typeof picture !== 'string', `the sample = ${picture}, want drawn`)
  assert.deepEqual(picture, sample())

  let looked = 0
  const has = (object: object, fields: string, of: string) => {
    looked++
    assert.deepEqual(Object.keys(object).sort(), fields.split(' ').sort(), of)
  }
  has(picture, 'schema at projects view active milestones items silent', 'the picture')
  for (const m of picture.milestones) {
    has(m, 'id project num name current rows', m.id)
    for (const r of m.rows) has(r, 'id project kind num name state closed usd pieces prs', r.id)
  }
  for (const id of [...picture.active, picture.view!]) assert.ok(picture.items[id], `${id} is named and is not among the items`)
  for (const item of Object.values(picture.items)) {
    has(item, 'id project kind num name stage started ended lead cost goals commits findings prs parts events', item.id)
    has(item.lead, 'session model state since doing', 'lead')
    has(item.cost, 'usd by unpriced', 'cost')
    has(item.cost.by, 'plan lead build review fix', 'cost.by')
    for (const g of item.goals) has(g, 'id text met', g.id)
    for (const p of item.prs!) has(p, 'number title url state part merged_at owner_merges since checks', `#${p.number}`)
    for (const part of item.parts) {
      has(part, 'num name state steps', `part ${part.num}`)
      for (const step of part.steps) {
        has(step, 'kind n agents', `a step of ${part.num}`)
        for (const a of step.agents) has(a, 'id title role harness model state needs started ended asked usd result beats', a.id)
      }
    }
  }
  assert.ok(looked > 50, `${looked} objects looked at`)
})
