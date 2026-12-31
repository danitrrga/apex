// The throwaway repository of a live script, on the real GitHub. Its name is written down before it is made, and no other
// repository is ever deleted.
import { randomBytes } from 'node:crypto';
import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { runGh, said, type Gh } from '../github/github.ts';
import { readText } from '../system/files.ts';

const written = (folder: string) => join(folder, 'repository');

/**
 * Makes a private repository in the account that is signed in and clones it into `<folder>/<name>/toy-repo`, a form of name
 * that `plasma prune` cleans out of Orca. A folder holds one repository: a second one there is an error.
 */
export async function makeRepository(folder: string, call: Gh = runGh): Promise<{ repository: string; clone: string }> {
  const account = (await said(call, ['api', 'user', '--jq', '.login'])).trim();
  const name = `apex-live-${randomBytes(6).toString('hex')}`;
  const repository = `${account}/${name}`;
  // before the call: after a lost answer the repository may be there, and only what is written down can be deleted
  await writeFile(written(folder), repository, { flag: 'wx' });
  await said(call, ['repo', 'create', repository, '--private', '--add-readme']);
  const clone = join(folder, name, 'toy-repo');
  await said(call, ['repo', 'clone', repository, clone]);
  return { repository, clone };
}

/** Deletes `repository` when it is the one that `makeRepository` wrote down in `folder`, and refuses any other. */
export async function deleteRepository(folder: string, repository: string, call: Gh = runGh): Promise<void> {
  const made = await readText(written(folder));
  if (repository !== made) throw new Error(`not deleted: ${repository} is not the repository that was made, ${made}`);
  await said(call, ['repo', 'delete', repository, '--yes']);
}
