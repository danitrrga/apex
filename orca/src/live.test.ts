// What the page says an agent does now: a tool call in words, the last three, and a tick for each of the last five minutes.
import { assert, test } from 'orca/testing'
import { hearing, inWords } from './live.ts'

test('a tool call in words', () => {
  for (const [tool, input, words] of [
    ['Edit', { file_path: 'C:\\r\\src\\thread.ts' }, 'Editing thread.ts'],
    ['Write', { file_path: '/r/a.test.ts' }, 'Writing a.test.ts'],
    ['Read', { file_path: '/r/plan.md' }, 'Reading plan.md'],
    ['Grep', { pattern: 'act\\(' }, 'Searching for act\\('],
    ['Bash', { command: 'npm test\necho done', description: 'Run the tests' }, 'Run the tests'],
    ['Bash', { command: 'npm test\necho done' }, 'npm test'],
    ['Task', null, 'Task'],
  ] as const) assert.equal(inWords(tool, input), words)
  assert.equal(inWords('Bash', { command: 'x'.repeat(500) }).length, 80)
})

test('the last three calls, oldest first, and the ticks of the last five minutes, at most one in 5 s', () => {
  const h = hearing()
  h.tie('term', 'ws')
  const call = (at: number, file: string) => h.call({ workspaceId: null, terminalId: 'term', tool: 'Read', input: { file_path: file } }, at)
  call(1000, 'a')
  call(1100, 'b')
  call(1102, 'c')
  assert.deepEqual(h.of('ws', 1103)?.ticks, [1000, 1100])
  call(1350, 'd')
  assert.deepEqual(h.of('ws', 1351), { steps: [[1100, 'Reading b'], [1102, 'Reading c'], [1350, 'Reading d']], ticks: [1100, 1350] })
  assert.deepEqual(h.of('ws', 1700)?.ticks, [])
  assert.equal(h.of('other', 1401), null)
})
