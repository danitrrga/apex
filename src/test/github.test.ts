// The open pull request of a branch, and which repository the live scripts may delete. No call reaches GitHub.
//
// Control, with closed ones counted too: pull request of the branch = the closed one, want the open one
// Control, with the name not compared with the one that was made: delete of another repository = sent, want refused
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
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
  const folder = await mkdtemp(join(tmpdir(), 'apex-test-live-'));
  const calls: string[][] = [];
  const hub: Gh = async (args) => {
    calls.push(args);
    return { code: 0, stdout: args[0] === 'api' ? 'someone\n' : '', stderr: '' };
  };
  const deletes = () => calls.filter((args) => args[0] === 'repo' && args[1] === 'delete');
  try {
    // nothing was made yet, so nothing may be deleted
    await assert.rejects(deleteRepository(folder, 'someone/toy', hub));
    const { repository, clone } = await makeRepository(folder, hub);
    const name = repository.replace('someone/', '');
    assert.match(repository, /^someone\/apex-live-[0-9a-f]+$/);
    assert.equal(clone, join(folder, name, 'toy-repo'));
    assert.deepEqual(calls.slice(1), [
      ['repo', 'create', repository, '--private', '--add-readme'],
      ['repo', 'clone', repository, clone],
    ]);

    const refused = await deleteRepository(folder, 'someone/toy', hub).then(() => false, () => true);
    assert.ok(refused && !deletes().length, 'delete of another repository = sent, want refused');
    await deleteRepository(folder, repository, hub);
    assert.deepEqual(deletes(), [['repo', 'delete', repository, '--yes']]);
  } finally {
    await rm(folder, { recursive: true, force: true });
  }
});
