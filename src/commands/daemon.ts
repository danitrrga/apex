// `apex daemon start|run|stop|status`.
import { homedir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { daemonPid, serve } from '../daemon/daemon.ts';
import { shown, type Led } from '../daemon/driver.ts';
import { daemonHome, readEvents, readThread, threadFolders } from '../daemon/store.ts';
import type { Host } from '../orca/host.ts';
import { orcaHost } from '../orca/orca.ts';
import { startApart } from '../system/processes.ts';
import { findProgram, findPython, run } from '../system/programs.ts';

const USAGE = 'usage: apex daemon start|run|stop|status\n';

export interface Options {
  out?: (line: string) => void;
  host?: Pick<Host, 'missing'>;
}

/** What a thread needs on this machine and is not here. */
async function missing(host: Pick<Host, 'missing'>): Promise<string[]> {
  const found: string[] = [];
  if (!findProgram('git')) found.push('git is not on PATH');
  const gh = findProgram('gh');
  if (!gh) found.push('gh is not on PATH');
  else if ((await run(gh, ['auth', 'status'])).code !== 0) found.push('gh is not logged in (`gh auth login`)');
  if (!findProgram('gitleaks')) found.push('gitleaks is not on PATH');
  if (!(await findPython())) found.push('no Python that runs is on PATH');
  const gone = await host.missing();
  if (gone) found.push(gone);
  return found;
}

/** Starts the daemon in the background when it is off. What keeps it from starting, or nothing. */
export async function startDaemon({ out = console.log, host = orcaHost() }: Options = {}): Promise<string | undefined> {
  const home = daemonHome();
  if (await daemonPid(home)) return undefined;
  const lacks = await missing(host);
  if (lacks.length) return lacks.join('\n');
  // not in the caller's folder, which Windows could not remove while the daemon is in it
  const where = { cwd: homedir(), env: { ...process.env, APEX_DAEMON_HOME: home } };
  await startApart(process.execPath, [join(import.meta.dirname, '../main.ts'), 'daemon', 'run'], where);
  for (let tries = 0; tries < 100; tries++) {
    const pid = await daemonPid(home).catch(() => undefined);
    if (pid) {
      out(`daemon: started (pid ${pid})`);
      return undefined;
    }
    await pause(100);
  }
  return 'the daemon was started and did not come up: `apex daemon run` shows why';
}

/** One line, and no control character of what an agent wrote reaches the terminal. */
const oneLine = (text: string) => text.replace(/\s+/g, ' ').replace(/[\u0000-\u001f\u007f-\u009f]/g, '');

async function status(out: (line: string) => void): Promise<void> {
  const home = daemonHome();
  const pid = await daemonPid(home);
  out(pid ? `daemon: running (pid ${pid})` : 'daemon: off');
  const lines: { waits: boolean; line: string }[] = [];
  for (const folder of await threadFolders(home)) {
    try {
      const thread = (await readThread(folder)) as Led | undefined;
      if (!thread) continue;
      const state = await shown(folder, thread);
      const why = thread.fault?.why ?? (state === 'waiting' ? thread.question?.question : thread.why);
      const note = (await readEvents(folder)).findLast((event) => event.type === 'note')?.payload as { text: string } | undefined;
      const last = note && `last: ${note.text.slice(0, 200)}`;
      lines.push({ waits: state === 'waiting' || state === 'needs-owner', line: [thread.id, state, why, last].filter(Boolean).map((part) => oneLine(part!)).join('  ') });
    } catch (error) {
      lines.push({ waits: true, line: `${folder}  cannot be read: ${(error as Error).message}` });
    }
  }
  // what waits for the owner comes first
  for (const { line } of lines.sort((a, b) => Number(b.waits) - Number(a.waits))) out(line);
}

export async function daemon(args: string[], options: Options = {}): Promise<number> {
  const out = options.out ?? console.log;
  const [verb, ...rest] = args;
  if (rest.length || !['start', 'run', 'stop', 'status'].includes(verb!)) {
    process.stderr.write(USAGE);
    return 2;
  }
  const home = daemonHome();
  if (verb === 'status') await status(out);
  else if (verb === 'run') {
    if (!(await serve(home))) {
      out('a daemon runs already');
      return 1;
    }
  } else if (verb === 'start') {
    const running = await daemonPid(home);
    const problem = running ? undefined : await startDaemon(options);
    if (running) out(`daemon: runs already (pid ${running})`);
    if (problem) {
      out(problem);
      return 1;
    }
  } else {
    // the daemon holds nothing that ending it could lose, and the drivers go on
    const pid = await daemonPid(home);
    if (pid) process.kill(pid);
    out(pid ? `daemon: stopped (pid ${pid}); the drivers go on` : 'daemon: off');
  }
  return 0;
}
