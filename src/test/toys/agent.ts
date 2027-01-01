// The one toy agent: what a live worker of the toy Orca does in place of its task, up to the end of its turn.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ToyOrca, ToyWorker } from './orca.ts';
import type { Work } from './steps.ts';

export const unitOf = (worker: ToyWorker): string => /([^\\/]+)-\d+\.md$/.exec(worker.brief)![1]!;

export interface Does {
  /** it ends with this question */
  asks?: string;
  /** it reports done and commits nothing */
  reports?: boolean;
  /** a seat that only reads changes a file */
  strays?: boolean;
  /** the file it commits, in place of one of its unit's name */
  file?: string;
}

export async function turn(orca: ToyOrca, work: Work, worker: ToyWorker, does: Does = {}): Promise<void> {
  const unit = unitOf(worker);
  const tree = worker.workspace;
  const run = (await work.branch(tree)).replace(/^apex-wt\//, '').replace(new RegExp(`-${unit}(-a\\d+)?$`), '');
  const folder = join(tree, '.apex-agent', run, unit);
  mkdirSync(folder, { recursive: true });
  const report = join(folder, 'report.json');
  const says = (data: object) => writeFileSync(report, JSON.stringify(data));
  let word = 'done';
  if (/^r\d/.test(unit)) {
    word = 'reviewed';
    says({});
    if (does.strays) await work.commit(tree, 'changed', 'by a seat that only reads\n');
  } else if (does.asks) {
    word = 'question';
    says({ status: 'question', question: does.asks });
  } else if (does.reports) {
    says({ status: 'done' });
  } else {
    await work.commit(tree, does.file ?? (unit.startsWith('resolve') ? 'shared' : unit), `${unit}\n`);
    says({ status: 'done', branch: await work.branch(tree) });
  }
  orca.says(worker.dispatch, `${word} ${report} commits=1`);
  orca.settles(worker.dispatch);
}
