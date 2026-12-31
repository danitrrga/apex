// GitHub, asked through `gh`: the one folder that does.
import { run, type Output } from '../system/programs.ts';

/** `gh` with `args`, in `cwd` when the repository is the one of that folder. */
export type Gh = (args: string[], cwd?: string) => Promise<Output>;

export const runGh: Gh = (args, cwd) => run('gh', args, { cwd });

/** What `gh` printed. A call that failed is an error, never an empty answer. */
export async function said(call: Gh, args: string[], cwd?: string): Promise<string> {
  const ran = await call(args, cwd);
  if (ran.code !== 0) throw new Error(`gh ${args[0]} ${args[1]} failed (exit ${ran.code}): ${ran.stderr.trim()}`);
  return ran.stdout;
}

export interface PullRequest {
  number: number;
  url: string;
  state: string;
  isDraft: boolean;
  headRefName: string;
  headRefOid: string;
  baseRefName: string;
  isCrossRepository: boolean;
}

export interface GitHub {
  openPullRequest(branch: string): Promise<PullRequest | undefined>;
}

/** The GitHub repository of the checkout in `cwd`. */
export function github(cwd: string, call: Gh = runGh): GitHub {
  return {
    async openPullRequest(branch) {
      const fields = 'number,url,state,isDraft,headRefName,headRefOid,baseRefName,isCrossRepository';
      const listed = await said(call, ['pr', 'list', '--head', branch, '--state', 'open', '--json', fields], cwd);
      // `--head` matches the name of the branch only, so a fork's branch of that name is listed too
      return (JSON.parse(listed) as PullRequest[]).find((pull) => !pull.isCrossRepository);
    },
  };
}
