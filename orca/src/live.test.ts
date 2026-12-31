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
  for (const [at, file] of [[1000, 'a'], [1100, 'b'], [1102, 'c'], [1400, 'd']] as const) {
    h.call({ workspaceId: null, terminalId: 'term', tool: 'Read', input: { file_path: file } }, at)
  }
  assert.deepEqual(h.of('ws', 1401), { steps: [[1100, 'Reading b'], [1102, 'Reading c'], [1400, 'Reading d']], ticks: [1400] })
  assert.deepEqual(h.of('ws', 1399)?.ticks, [1100, 1400])
  assert.equal(h.of('other', 1401), null)
})
