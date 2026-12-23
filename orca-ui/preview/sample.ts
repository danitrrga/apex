// A busy phase for the preview: a run of six workers in every state, three PRs (one held for the owner), a plan with parts and three
// days of activity. The View is made by the plugin's own `view()`, so the preview shows what the worker would post. Neutral names only.
import { samePath, view, type Live, type PanelData, type View } from '../../orca/src/model'

const S = 1000
const M = 60 * S
const H = 60 * M

export function sampleView(now: number): View {
  const t = (ago: number) => (now - ago) / 1000
  const iso = (ago: number) => new Date(now - ago).toISOString()
  const wt = (u: string) => `/work/sample-app/03-${u}`
  const data: PanelData = {
    project: 'sample-app',
    phase: { name: '03-checkout-retry', dir: '/work/sample-app/.apex/milestones/v2/phases/03-checkout-retry', milestone: 'v2', stage: 'executing',
      part: 2, parts: 3, branch: 'apex/v2-03-checkout-retry', progress: 0.56 },
    candidates: [],
    roadmap: [
      { name: '01-accounts', stage: 'closed', open: false, current: false, parts: [] },
      { name: '02-cart-api', stage: 'closed', open: false, current: false, parts: [] },
      { name: '03-checkout-retry', stage: 'executing', open: true, current: true,
        parts: [{ name: '03.1-retry-queue', stage: 'closed' }, { name: '03.2-webhooks', stage: 'executing' }, { name: '03.3-dashboard', stage: null }] },
      { name: '04-invoices', stage: 'discuss', open: true, current: false, parts: [] },
      { name: '05-onboarding', stage: null, open: true, current: false, parts: [] }
    ],
    run: {
      run: '03.2-webhooks-4f2a91c-1', part: '03.2-webhooks', state: 'active', alive: true, step: 'wave 2', started: t(38 * M), result: null,
      waves: [{ n: 1, tasks: ['T1', 'T2'] }, { n: 2, tasks: ['T3', 'T4'] }],
      workers: [
        { unit: 'T1', role: 'executor', agent: 'claude', model: 'sonnet', state: 'succeeded', released: true, asking: false,
          line: 'done T1 tests=12 commits=3', started: t(37 * M), worktree: wt('T1') },
        { unit: 'T2', role: 'executor', agent: 'claude', model: 'opus', state: 'succeeded', released: true, asking: false,
          line: 'done T2 tests=4 commits=2', started: t(36 * M), worktree: wt('T2') },
        { unit: 'T3', role: 'executor', agent: 'claude', model: 'sonnet', state: 'running', released: false, asking: false,
          line: null, started: t(14 * M), worktree: wt('T3') },
        { unit: 'T4', role: 'executor', agent: 'claude', model: 'opus', state: 'running', released: false, asking: true,
          line: null, started: t(12 * M), worktree: wt('T4') },
        { unit: 'r1-review', role: 'reviewer', agent: 'gemini', model: 'gemini-4-neon', state: 'running', released: false, asking: false,
          line: null, started: t(2 * M), worktree: wt('r1-review') },
        { unit: 'fix-1', role: 'fixer', agent: 'claude', model: 'sonnet', state: 'failed', released: true, asking: false,
          line: 'blocked: the webhook signature test needs a secret the sandbox does not have', started: t(25 * M), worktree: wt('fix-1') }
      ]
    },
    activity: [
      { at: iso(40 * S), kind: 'worker', text: 'r1-review started (reviewer, gemini-4-neon)' },
      { at: iso(6 * M), kind: 'evidence', text: 'checks passed at 4f2a91c' },
      { at: iso(12 * M), kind: 'worker', text: 'T4 started (executor, opus)' },
      { at: iso(14 * M), kind: 'worker', text: 'T3 started (executor, sonnet)' },
      { at: iso(19 * M), kind: 'run', text: 'wave run 03.2-webhooks-4f2a91c-1: wave 1 merged' },
      { at: iso(25 * M), kind: 'round', text: 'round use red head 9c1e0d2: test_signature fails' },
      { at: iso(38 * M), kind: 'run', text: 'wave run 03.2-webhooks-4f2a91c-1 started' },
      { at: iso(52 * M), kind: 'stage', text: 'stage executing part 2 branch apex/v2-03-checkout-retry' },
      { at: iso(26 * H), kind: 'stage', text: 'stage reviewing part 1' },
      { at: iso(27 * H), kind: 'evidence', text: 'checks failed (rc 1) at 1b77e3a' },
      { at: iso(30 * H), kind: 'stage', text: 'stage executing part 1' },
      { at: iso(50 * H), kind: 'stage', text: 'stage postmortem' },
      { at: iso(51 * H), kind: 'stage', text: 'stage planning' }
    ],
    cost: null,
    prs: null
  }
  const slow: PanelData = {
    ...data,
    cost: { workers: { T1: { usd: 0.84, tokens: 1 }, T2: { usd: 2.41, tokens: 1 }, T3: { usd: 0.37, tokens: 1 }, T4: { usd: 1.12, tokens: 1 },
      'fix-1': { usd: 0.29, tokens: 1 }, 'r1-review': { usd: null, tokens: null } }, phase: { usd: 14.83, unread: [] } },
    prs: [
      { number: 31, title: 'feat(retry): a failed charge is retried with backoff', url: 'https://github.com/example/sample-app/pull/31',
        head: '4f2a91c'.padEnd(40, '0'), severity: 'high', tags: ['area:payments'], state: 'open',
        gate: { state: 'pending', text: 'high [area:payments]: owes 2 reviewers of two families, 1 read so far' },
        checks: { passed: 7, total: 8, failed: [], pending: ['apex tests (2)'] }, armed: false, owner: false,
        action: 'Waiting.', why: 'The required checks or the Review gate are still pending, and auto-merge is not armed.', can_arm: false, can_merge: false },
      { number: 29, title: 'feat(webhooks): verify the signature before reading the body', url: 'https://github.com/example/sample-app/pull/29',
        head: '9c1e0d2'.padEnd(40, '0'), severity: 'critical', tags: ['area:security'], state: 'open',
        gate: { state: 'pending', text: 'critical [area:security]: review record valid at 9c1e0d2; owner merges' },
        checks: { passed: 8, total: 8, failed: [], pending: [] }, armed: false, owner: true,
        action: 'Owner merges.', why: 'This PR is held for the owner: the Review gate or a `review` label says so.', can_arm: false, can_merge: true, merge_needs_admin: true },
      { number: 27, title: 'refactor(cart): one money type', url: 'https://github.com/example/sample-app/pull/27',
        head: '1b77e3a'.padEnd(40, '0'), severity: 'medium', tags: [], state: 'open',
        gate: { state: 'success', text: 'medium []: review record valid at 1b77e3a' },
        checks: { passed: 6, total: 8, failed: ['apex tests (1)', 'lint'], pending: [] }, armed: false, owner: false,
        action: 'A required check is failing: apex tests (1), lint.', why: 'Fix it and push.', can_arm: false, can_merge: false }
    ]
  }
  const live = new Map<string, Live>([
    [samePath(wt('T3')), { workspaceId: 'w3', terminalId: 't3', state: 'working', since: now - 4 * S,
      tool: { name: 'Bash', summary: 'python -m pytest tests/test_webhooks.py -q', at: now - 3 * S } }],
    [samePath(wt('T4')), { workspaceId: 'w4', terminalId: 't4', state: 'waiting', since: now - 90 * S,
      tool: { name: 'Edit', summary: 'app/payments/retry.py', at: now - 2 * M } }],
    [samePath(wt('r1-review')), { workspaceId: 'w5', terminalId: 't5', state: 'working', since: now - 10 * S,
      tool: { name: 'Read', summary: 'app/webhooks/signature.py', at: now - 8 * S } }],
    [samePath(wt('T1')), { workspaceId: 'w1', terminalId: 't1', state: 'done', since: now - 20 * M, tool: null }]
  ])
  return view(data, slow, live, now - 2 * S)
}
