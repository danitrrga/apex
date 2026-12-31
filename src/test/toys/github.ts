// A GitHub in memory that keeps what was written to it. The form of each answer is the one of github-answers.json, taken from
// the real one; a call that is not there throws, so no answer is guessed.
import type { PullRequest } from '../../github/github.ts';
import type { Output } from '../../system/programs.ts';

const FIELDS = 'number,url,state,isDraft,headRefName,headRefOid,baseRefName,isCrossRepository';

export class ToyGitHub {
  /** newest first, as `gh pr list` gives them */
  pulls: PullRequest[] = [];

  run = async (args: string[]): Promise<Output> => {
    const [head, state] = [args[3], args[5]];
    const known = `pr list --head ${head} --state ${state} --json ${FIELDS}`;
    if (args.join(' ') !== known || (state !== 'open' && state !== 'all')) {
      throw new Error(`not in github-answers.json: gh ${args.join(' ')}`);
    }
    const found = this.pulls.filter((pull) => pull.headRefName === head && (state === 'all' || pull.state === 'OPEN'));
    return { code: 0, stdout: JSON.stringify(found), stderr: '' };
  };
}
