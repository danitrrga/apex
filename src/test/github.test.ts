// The open pull request of a branch, and which repository the live scripts may delete. No call reaches GitHub.
//
// Control, with closed ones counted too: pull request of the branch = the closed one, want the open one
// Control, with the id not compared with the one of the creation: delete with another id = sent, want refused
import assert from 'node:assert/strict';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { github, type Gh, type PullRequest } from '../github/github.ts';
import { deleteRepository, makeRepository } from '../live/repository.ts';
import recording from './toys/github-answers.json' with { type: 'json' };
import { ToyGitHub } from './toys/github.ts';

const recorded = recording['pr list'];

function toy(): ToyGitHub {
  const hub = new ToyGitHub();
  hub.pulls = recorded.filter((call) => call.state === 'all').flatMap((call) => call.answer as PullRequest[]);
  return hub;
}

test('the toy answers each recorded call as GitHub did', async () => {
  assert.ok(recorded.length, 'no recorded call was read');
  const hub = toy();
  for (const { branch, state, answer } of recorded) {
    const args = ['pr', 'list', '--head', branch, '--state', state, '--json', 'number,url,state,isDraft,headRefName,headRefOid,baseRefName,isCrossRepository'];
    assert.deepEqual(JSON.parse((await hub.run(args)).stdout), answer);
  }
});

test('the pull request of a branch is its open one', async () => {
  const hub = toy();
  const open = hub.pulls.find((pull) => pull.headRefName === 'apex/open')!;
  // a newer one of the same branch, closed again: GitHub lists it first
  hub.pulls.unshift({ ...open, number: 8, state: 'CLOSED' });
  const found = await github('.', hub.run).openPullRequest('apex/open');
  const got = found?.state === 'CLOSED' ? 'the closed one' : found ? `number ${found.number}` : 'none';
  assert.deepEqual(found, open, `pull request of the branch = ${got}, want the open one`);
  for (const branch of ['apex/merged', 'no-such-branch']) {
    assert.equal(await github('.', hub.run).openPullRequest(branch), undefined, `pull request of ${branch}`);
  }
});

test('a pull request from a fork is never the branch’s own', async () => {
  const hub = toy();
  const open = hub.pulls.find((pull) => pull.headRefName === 'apex/open')!;
  // a fork's branch of the same name, opened later: GitHub lists it first
  hub.pulls.unshift({ ...open, number: 8, isCrossRepository: true });
  const found = await github('.', hub.run).openPullRequest('apex/open');
  assert.equal(found?.number, open.number, `pull request of the branch = number ${found?.number}, want ${open.number}`);
  const forked = await github('.', hub.run).openPullRequest('apex/forked');
  assert.equal(forked, undefined, `pull request of apex/forked = number ${forked?.number}, want none`);
});

test('a gh that fails is not an answer of no pull request', async () => {
  const failing: Gh = async () => ({ code: 1, stdout: '', stderr: 'HTTP 502' });
  await assert.rejects(github('.', failing).openPullRequest('apex/open'), /HTTP 502/);
});

test('the live scripts delete the repository they made, and no other', async () => {
  /** a GitHub that made one repository; `now` is what it has under that name later, `answers` false for a lost answer */
  async function world({ now = {}, answers = true }: { now?: object; answers?: boolean } = {}) {
    const folder = await mkdtemp(join(tmpdir(), 'apex-test-live-'));
    const calls: string[][] = [];
    let made: { id: number; full_name: string; private: boolean } | undefined;
    const hub: Gh = async (args) => {
      calls.push(args);
      const ok = (stdout = '') => ({ code: 0, stdout, stderr: '' });
      if (args[1] === 'user') return ok('someone\n');
      if (args[1] === 'user/repos') {
        made = { id: 4711, full_name: `someone/${args[3]!.replace('name=', '')}`, private: args.includes('private=true') };
        return answers ? ok(JSON.stringify(made)) : { code: 1, stdout: '', stderr: 'timeout' };
      }
      return args[0] === 'api' ? ok(JSON.stringify({ ...made, ...now })) : ok();
    };
    return { folder, hub, calls, deletes: () => calls.filter((args) => args[1] === 'delete' || args.includes('DELETE')) };
  }

  const right = await world();
  const { repository, clone } = await makeRepository(right.folder, right.hub);
  assert.match(repository, /^someone\/apex-live-[0-9a-f]{12}$/);
  assert.equal(clone, join(right.folder, repository.replace('someone/', ''), 'toy-repo'));
  await deleteRepository(right.folder, right.hub);
  assert.deepEqual(right.deletes(), [['repo', 'delete', repository, '--yes']]);

  const other = await world({ now: { id: 4712 } });
  await makeRepository(other.folder, other.hub);
  const renamed = await world({ now: { full_name: 'someone/toy' } });
  await makeRepository(renamed.folder, renamed.hub);
  const lost = await world({ answers: false });
  await assert.rejects(makeRepository(lost.folder, lost.hub), /timeout/);
  const none = await world();
  const foreign = await world();
  await writeFile(join(foreign.folder, 'repository'), 'someone/toy\n4711\n');
  for (const [what, w] of Object.entries({ 'another id': other, 'another name': renamed, 'no id': lost, 'nothing made': none, 'a name of no live script': foreign })) {
    const refused = await deleteRepository(w.folder, w.hub).then(() => false, () => true);
    assert.ok(refused && !w.deletes().length, `delete with ${what} = sent, want refused`);
  }
  await Promise.all([right, other, renamed, lost, none, foreign].map((w) => rm(w.folder, { recursive: true, force: true })));
});
