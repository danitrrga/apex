// The throwaway repository of a live script, on the real GitHub. Its name is written down before it is made and GitHub's id
// for it after, and only a repository with both is ever deleted.
import { randomBytes } from 'node:crypto';
import { appendFile, writeFile } from 'node:fs/promises';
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
  // before the call: after a lost answer a repository may be there that nobody knows of
  await writeFile(written(folder), `${repository}\n`, { flag: 'wx' });
  const made = JSON.parse(await said(call, [
    'api', 'user/repos', '-f', `name=${name}`, '-f', 'description=A throwaway test of Apex. The run that made it deletes it.',
    '-F', 'private=true', '-F', 'auto_init=true',
  ])) as { id: number; full_name: string; private: boolean };
  if (made.full_name !== repository || made.private !== true) throw new Error(`GitHub made ${made.full_name}, private: ${made.private}, want ${repository}, private`);
  await appendFile(written(folder), `${made.id}\n`);
  const clone = join(folder, name, 'toy-repo');
  await said(call, ['repo', 'clone', repository, clone]);
  return { repository, clone };
}

/**
 * Deletes the repository that `makeRepository` made in `folder`: the one GitHub has under the full name that was written down
 * must have the id of the answer to its creation. Without an id, or with another one, nothing is deleted and the error says so.
 */
export async function deleteRepository(folder: string, call: Gh = runGh): Promise<void> {
  const [repository = '', id = ''] = (await readText(written(folder))).split('\n');
  if (!/^[\w.-]+\/apex-live-[0-9a-f]{12}$/.test(repository)) throw new Error(`not deleted: ${repository} is no name of a live script`);
  if (!/^\d+$/.test(id)) throw new Error(`not deleted: GitHub never answered with the id of ${repository}, look whether it is there`);
  const now = JSON.parse(await said(call, ['api', `repos/${repository}`])) as { id: number; full_name: string };
  if (`${now.id}` !== id || now.full_name !== repository) {
    throw new Error(`not deleted: ${now.full_name} has the id ${now.id}, and ${repository} was made with ${id}`);
  }
  await said(call, ['repo', 'delete', repository, '--yes']);
}
