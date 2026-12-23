// A sample of `apex panel`'s JSON that the tests share.
import type { PanelData } from './model'

const WT = 'C:\\ws\\apex\\01-T1'

/** What `apex panel` prints for a phase with a run of three workers, for the tests. */
export const DATA: PanelData = {
  project: 'atlas',
  phase: { name: '01-a', dir: '/r/.apex/milestones/v1/phases/01-a', milestone: 'v1', stage: 'executing', part: 1, parts: 2, branch: 'apex/v1-01-a', progress: 0.44 },
  candidates: [],
  roadmap: [{ name: '01-a', stage: 'executing', open: true, current: true, parts: [] }],
  run: {
    run: '01-a-abc-1', part: '01-a', state: 'active', alive: true, step: 'wave 1', started: 1000, result: null, waves: [{ n: 1, tasks: ['T1', 'T2'] }],
    workers: [
      { unit: 'T2', role: 'executor', agent: 'claude', model: 'opus', state: 'succeeded', released: true, asking: false, line: 'done T2', started: 1010, worktree: 'C:/ws/apex/01-T2' },
      { unit: 'T1', role: 'executor', agent: 'claude', model: 'sonnet', state: 'running', released: false, asking: false, line: null, started: 1005, worktree: WT },
      { unit: 'fix-1', role: 'fixer', agent: 'claude', model: 'claude-sonnet-5-5', state: 'failed', released: true, asking: false, line: 'blocked: no test', started: 1020, worktree: null }
    ]
  },
  activity: [{ at: new Date(1000 * 1000).toISOString(), kind: 'stage', text: 'stage executing' }],
  cost: null,
  prs: null
}
