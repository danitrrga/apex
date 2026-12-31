// Seen red on the click as it was, `{ item, agent: undefined }`: `the lead's chat was asked for with a field that is no JSON: agent`.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { orcaHost } from './host.ts'

test('a click asks with JSON alone, or the real Orca refuses it: "input: Invalid input"', async () => {
  const asked: unknown[] = []
  const host = orcaHost({ plugin: {
    on: () => {},
    request: async (_name, input) => {
      const empty = Object.entries(input as object).filter(([, value]) => value === undefined).map(([name]) => name)
      assert.deepEqual(empty, [], `the lead's chat was asked for with a field that is no JSON: ${empty}`)
      asked.push(input)
      return { ok: true, message: '' }
    },
  } })
  await host.openAgent('shop:v1/phase/01')
  await host.openAgent('shop:v1/phase/01', '01/T1')
  assert.deepEqual(asked, [{ item: 'shop:v1/phase/01' }, { item: 'shop:v1/phase/01', agent: '01/T1' }])
})
